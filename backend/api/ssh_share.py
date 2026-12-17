# api/ssh_share.py
import asyncio
import json
import logging

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Literal

from models import Host
from services.shared_session import SharedSessionManager
from services.ssh_service_registry import get_ssh_service_by_session_id

router = APIRouter(prefix="/api/ssh", tags=["ssh-share"])
logger = logging.getLogger(__name__)


class ShareCreateRequest(BaseModel):
    permission: Literal["read_only", "read_write"] = "read_only"
    ttl_minutes: int = 60  # 1~1440


@router.post("/{host_id}/share")
async def create_ssh_share(
        host_id: int,
        body: ShareCreateRequest,
        session_id: str,  # 从前端传入当前 terminal 的 session_id（需前端在 URL 或 header 中传递）
):
    # 验证主机存在
    host = await Host.get_or_none(id=host_id)
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")

    # 验证 session_id 对应的 SSHService 是否活跃
    ssh_service = get_ssh_service_by_session_id(session_id)
    if not ssh_service or not ssh_service.connected:
        raise HTTPException(status_code=400, detail="当前 SSH 会话未连接")

    # 创建分享
    manager = SharedSessionManager.get_instance()
    token = manager.create_share(
        owner_session_id=session_id,
        host_id=host_id,
        permission=body.permission,
        ttl_minutes=min(max(body.ttl_minutes, 1), 1440),  # 限制 1~24 小时
    )

    share_url = f"/terminal?share={token}"
    return {
        "token": token,
        "url": share_url,
        "permission": body.permission,
        "expires_in_minutes": body.ttl_minutes,
    }


@router.delete("/share/{token}")
async def end_ssh_share(token: str):
    manager = SharedSessionManager.get_instance()
    session = manager.get_session(token)
    if not session:
        raise HTTPException(status_code=404, detail="分享会话不存在或已过期")

    # ✅ 正确：按 token 结束单个分享
    ended_session = manager.end_share_by_token(token)
    if not ended_session:
        raise HTTPException(status_code=404, detail="分享会话已结束")

    # 关闭所有 viewers
    close_tasks = []
    for ws in list(ended_session.viewers):
        try:
            close_tasks.append(
                ws.send_text(
                    json.dumps({"type": "share_ended", "reason": "Owner ended the sharing session."})
                )
            )
            close_tasks.append(ws.close())
        except Exception as e:
            logger.debug(f"准备关闭 viewer 时出错: {e}")

    if close_tasks:
        await asyncio.gather(*close_tasks, return_exceptions=True)

    ended_session.viewers.clear()
    return {"detail": "分享已结束"}