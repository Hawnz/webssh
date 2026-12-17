# websocket/terminal_ws.py
import base64
import io
import json
import logging
import uuid

import paramiko
from fastapi import APIRouter, WebSocket
from starlette.websockets import WebSocketDisconnect

from models import Host
from services.shared_session import SharedSessionManager
from services.ssh_service import SSHService

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ws", tags=["terminal"])


@router.websocket("/ssh/{id}")
async def websocket_terminal(websocket: WebSocket, id: int):
    await websocket.accept()
    # 优先使用前端传入的 session_id，便于录像与终端一一对应
    session_id = websocket.query_params.get("session_id") or str(uuid.uuid4())
    # 初始终端尺寸，避免录像文件使用默认 80x24
    try:
        initial_cols = int(websocket.query_params.get("cols", 80))
        initial_rows = int(websocket.query_params.get("rows", 24))
    except (TypeError, ValueError):
        initial_cols, initial_rows = 80, 24
    logger.info(f"🔗 WebSocket 连接建立: host_id={id} | Session-ID: {session_id} | Term: {initial_cols}x{initial_rows}")

    host = await Host.get_or_none(id=id).prefetch_related('ssh_key')
    if not host:
        await websocket.send_text(json.dumps({"type": "error", "content": "主机不存在"}))
        await websocket.close(code=4000)
        return

    connect_kwargs = {
        "host": host.hostname,
        "port": host.port,
        "user": host.username,
    }

    if host.password:
        connect_kwargs["password"] = host.password
    elif host.ssh_key:
        try:
            encoded_key = host.ssh_key.private_key
            if not encoded_key:
                raise ValueError("私钥数据为空")
            pem_data = base64.b64decode(encoded_key).decode('utf-8')
            pkey = paramiko.RSAKey(file_obj=io.StringIO(pem_data), password=host.ssh_key.passphrase)
            connect_kwargs["pkey"] = pkey
        except Exception as e:
            error_msg = f"私钥解析失败: {str(e)}"
            logger.error(error_msg)
            await websocket.send_text(json.dumps({"type": "error", "content": error_msg}))
            await websocket.close(code=4002)
            return
    else:
        await websocket.send_text(json.dumps({"type": "error", "content": "缺少认证信息"}))
        await websocket.close(code=4001)
        return

    ssh_service = SSHService(
        websocket,
        session_id,
        host_id=id,
        cols=initial_cols,
        rows=initial_rows,
    )

    try:
        await ssh_service.connect(**connect_kwargs)
        # 👇 控制消息：通知前端真实 session_id
        await websocket.send_text(json.dumps({"type": "session_id", "content": session_id}))

        while True:
            raw_data = await websocket.receive()
            msg_type = raw_data.get("type")

            if msg_type in ("websocket.disconnect", "websocket.close"):
                break

            # ========== 终端原始输入：二进制字节流 ==========
            if msg_type == "websocket.receive" and "bytes" in raw_data:
                data_bytes: bytes = raw_data["bytes"]
                if data_bytes:  # 忽略空字节
                    await ssh_service.send_input_bytes(data_bytes)

            # ========== 控制消息：仅处理合法 JSON 文本 ==========
            elif msg_type == "websocket.receive" and "text" in raw_data:
                text: str = raw_data["text"]
                if not text:
                    continue

                try:
                    msg = json.loads(text)
                except json.JSONDecodeError:
                    logger.warning(f"忽略非法 JSON 文本: {repr(text[:50])}")
                    continue  # ⚠️ 不再回退为输入！

                msg_type_inner = msg.get("type")
                if msg_type_inner == "resize":
                    await ssh_service.resize(
                        cols=msg.get("cols", 80),
                        rows=msg.get("rows", 24)
                    )
                elif msg_type_inner == "ping":
                    await websocket.send_text(json.dumps({"type": "pong"}))
                else:
                    logger.warning(f"未知控制消息类型: {msg_type_inner}")

    except WebSocketDisconnect:
        logger.info(f"WebSocket 断开 | Session-ID: {session_id}")
    except Exception as e:
        logger.error(f"连接异常: {e} | Session-ID: {session_id}", exc_info=True)
        try:
            await websocket.send_text(json.dumps({"type": "error", "content": str(e)}))
        except:
            pass
    finally:
        await ssh_service.disconnect()


# 共享终端部分保持不变（假设它也遵循相同原则）
@router.websocket("/share/{token}")
async def websocket_shared_terminal(websocket: WebSocket, token: str):
    await websocket.accept()
    manager = SharedSessionManager.get_instance()
    shared_session = manager.get_session(token)

    if not shared_session:
        await websocket.send_text(json.dumps({"type": "error", "content": "无效或已过期的分享链接"}))
        await websocket.close(code=4004)
        return

    shared_session.add_viewer(websocket)
    logger.info(f"👥 Viewer 加入分享: token={token}, viewers={len(shared_session.viewers)}")

    try:
        await websocket.send_text(json.dumps({
            "type": "share_joined",
            "permission": shared_session.permission,
            "host_id": shared_session.host_id
        }))

        while True:
            raw_data = await websocket.receive()
            msg_type = raw_data.get("type")

            if msg_type in ("websocket.disconnect", "websocket.close"):
                break

            # 👇 新增：处理 viewer 的原始输入字节（仅 read_write）
            if shared_session.permission == "read_write" and "bytes" in raw_data:
                data_bytes: bytes = raw_data["bytes"]
                if data_bytes:
                    from services.ssh_service_registry import get_ssh_service_by_session_id
                    owner_service = get_ssh_service_by_session_id(shared_session.owner_session_id)
                    if owner_service and owner_service.connected:
                        await owner_service.send_input_bytes(data_bytes)
                # 注意：read_only 时直接忽略 bytes，无需 else

            # 处理控制消息（resize 等），仅 text
            if "text" in raw_data:
                try:
                    msg = json.loads(raw_data["text"])
                    from services.ssh_service_registry import get_ssh_service_by_session_id
                    owner_service = get_ssh_service_by_session_id(shared_session.owner_session_id)
                    if not owner_service or not owner_service.connected:
                        continue

                    if msg["type"] == "resize":
                        await owner_service.resize(msg["cols"], msg["rows"])
                    elif msg["type"] == "ping":
                        await websocket.send_text(json.dumps({"type": "pong"}))
                    # 可扩展其他控制消息
                except Exception as e:
                    logger.error(f"处理 viewer 控制消息失败: {e}")

    except Exception as e:
        logger.error(f"Viewer 连接异常: {e}", exc_info=True)
    finally:
        shared_session.remove_viewer(websocket)
        logger.info(f"👋 Viewer 退出分享: token={token}")