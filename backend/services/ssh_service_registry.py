# services/ssh_service_registry.py
from typing import Dict, TYPE_CHECKING
from services.shared_session import SharedSessionManager

if TYPE_CHECKING:
    from services.ssh_service import SSHService

_active_sessions: Dict[str, "SSHService"] = {}


def register_ssh_service(session_id: str, service) -> None:
    _active_sessions[session_id] = service


def unregister_ssh_service(session_id: str) -> None:
    # 自动结束该 session 的所有分享
    manager = SharedSessionManager.get_instance()
    manager.end_all_shares_by_owner(session_id)

    # 再移除 SSH 服务
    _active_sessions.pop(session_id, None)


def get_ssh_service_by_session_id(session_id: str):
    return _active_sessions.get(session_id)
