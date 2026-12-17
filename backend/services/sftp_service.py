# services/sftp_service.py
import asyncio
import base64
import io
from typing import Tuple

import paramiko
from models import Host


class SFTPError(Exception):
    pass


def _build_ssh_client(host: Host) -> paramiko.SSHClient:
    """构建已认证的 SSH 客户端（同步函数）"""
    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    connect_kwargs = {
        "hostname": host.hostname,
        "port": host.port,
        "username": host.username,
        "timeout": 10,
        "banner_timeout": 20,
        "allow_agent": False,
        "look_for_keys": False,
    }

    if host.password:
        connect_kwargs["password"] = host.password
    elif host.ssh_key and host.ssh_key.private_key:
        try:
            pem_data = base64.b64decode(host.ssh_key.private_key).decode('utf-8')
            pkey = paramiko.RSAKey(file_obj=io.StringIO(pem_data), password=host.ssh_key.passphrase)
            connect_kwargs["pkey"] = pkey
        except Exception as e:
            raise SFTPError(f"私钥解析失败: {e}")
    else:
        raise SFTPError("缺少有效的认证信息（密码或私钥）")

    ssh.connect(**connect_kwargs)
    return ssh


async def open_sftp_session(host: Host) -> Tuple[paramiko.SFTPClient, paramiko.SSHClient]:
    loop = asyncio.get_event_loop()
    try:
        ssh = await loop.run_in_executor(None, _build_ssh_client, host)
        sftp = await loop.run_in_executor(None, ssh.open_sftp)
        return sftp, ssh
    except Exception as e:
        raise SFTPError(f"SFTP 连接失败: {e}")


async def close_sftp_session(sftp: paramiko.SFTPClient, ssh: paramiko.SSHClient):
    loop = asyncio.get_event_loop()
    try:
        await loop.run_in_executor(None, sftp.close)
    except Exception:
        pass
    try:
        await loop.run_in_executor(None, ssh.close)
    except Exception:
        pass
