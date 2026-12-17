# api/host_connection_test.py
import io
import base64
import paramiko
import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from models import Host, SSHKey  # 确保路径正确

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/hosts", tags=["hosts"])


class ConnectionTestRequest(BaseModel):
    host_id: Optional[int] = None
    hostname: Optional[str] = None
    port: Optional[int] = None
    username: Optional[str] = None
    password: Optional[str] = None
    ssh_key_id: Optional[int] = None


class ConnectionTestResponse(BaseModel):
    success: bool
    message: str


def _parse_private_key(encoded_key: str, passphrase: Optional[str] = None) -> paramiko.PKey:
    """复用自 terminal_ws.py 的私钥解析逻辑"""
    try:
        pem_data = base64.b64decode(encoded_key).decode('utf-8')
        for key_class in [paramiko.RSAKey, paramiko.Ed25519Key, paramiko.ECDSAKey]:
            try:
                return key_class(file_obj=io.StringIO(pem_data), password=passphrase)
            except paramiko.SSHException:
                continue
        raise ValueError("不支持的私钥格式")
    except Exception as e:
        raise ValueError(f"私钥解析失败: {e}")


@router.post("/test-connection", response_model=ConnectionTestResponse)
async def test_host_connection(data: ConnectionTestRequest):
    """
    测试 SSH 连接是否可用。
    支持两种模式：
      - 传 host_id：从数据库加载配置（推荐）
      - 手动传参：用于创建前预验证
    """
    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    connect_kwargs = {}

    try:
        if data.host_id is not None:
            host = await Host.get_or_none(id=data.host_id).prefetch_related('ssh_key')
            if not host:
                return ConnectionTestResponse(success=False, message="主机不存在")

            connect_kwargs.update({
                "hostname": host.hostname,
                "port": host.port,
                "username": host.username,
            })

            if host.password:
                connect_kwargs["password"] = host.password
            elif host.ssh_key and host.ssh_key.private_key:
                pkey = _parse_private_key(
                    host.ssh_key.private_key,
                    host.ssh_key.passphrase
                )
                connect_kwargs["pkey"] = pkey
            else:
                return ConnectionTestResponse(success=False, message="主机缺少认证信息")

        else:
            # 手动参数校验
            if not all([data.hostname, data.port, data.username]):
                return ConnectionTestResponse(success=False, message="缺少必要参数：hostname, port, username")

            connect_kwargs.update({
                "hostname": data.hostname,
                "port": data.port,
                "username": data.username,
            })

            if data.password:
                connect_kwargs["password"] = data.password
            elif data.ssh_key_id:
                ssh_key = await SSHKey.get_or_none(id=data.ssh_key_id)
                if not ssh_key or not ssh_key.private_key:
                    return ConnectionTestResponse(success=False, message="SSH 密钥不存在或内容为空")
                pkey = _parse_private_key(ssh_key.private_key, ssh_key.passphrase)
                connect_kwargs["pkey"] = pkey
            else:
                return ConnectionTestResponse(success=False, message="必须提供密码或 SSH 密钥 ID")

        # 尝试连接
        client.connect(
            **connect_kwargs,
            timeout=10,
            look_for_keys=False,
            allow_agent=False,
            auth_timeout=10
        )

        # 验证会话有效性
        stdin, stdout, stderr = client.exec_command('echo "OK"', timeout=5)
        output = stdout.read().decode().strip()
        if "OK" not in output:
            return ConnectionTestResponse(success=False, message="SSH 连接成功但命令执行异常")

        return ConnectionTestResponse(success=True, message="连接成功")

    except Exception as e:
        error_str = str(e)
        logger.error(f"SSH 测试连接失败: {error_str}")

        if "Authentication failed" in error_str:
            msg = "认证失败：用户名、密码或私钥不正确"
        elif "timed out" in error_str or "Timeout" in error_str:
            msg = "连接超时：请检查主机地址、端口及网络"
        elif "No route to host" in error_str or "Name or service not known" in error_str:
            msg = "无法访问主机：IP 或域名无效"
        elif "not a valid" in error_str and "private key" in error_str:
            msg = "私钥格式无效或密码错误"
        else:
            msg = f"连接失败：{error_str[:120]}"

        return ConnectionTestResponse(success=False, message=msg)

    finally:
        client.close()
