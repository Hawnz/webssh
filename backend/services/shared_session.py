# services/shared_session.py
import logging
from datetime import datetime, timedelta
from typing import Dict, Set, Optional, List, Literal
from uuid import uuid4

from fastapi import WebSocket

logger = logging.getLogger(__name__)

SharePermission = Literal["read_only", "read_write"]


class SharedSession:
    def __init__(
            self,
            owner_session_id: str,
            host_id: int,
            permission: SharePermission,
            ttl_minutes: int = 60,
    ):
        self.token = str(uuid4())
        self.owner_session_id = owner_session_id
        self.host_id = host_id
        self.permission = permission
        self.created_at = datetime.utcnow()
        self.expires_at = self.created_at + timedelta(minutes=ttl_minutes)
        self.viewers: Set[WebSocket] = set()
        self.active = True

    def is_expired(self) -> bool:
        return datetime.utcnow() > self.expires_at

    def add_viewer(self, ws: WebSocket):
        self.viewers.add(ws)

    def remove_viewer(self, ws: WebSocket):
        self.viewers.discard(ws)


class SharedSessionManager:
    _instance: Optional["SharedSessionManager"] = None

    # 所有活跃的分享会话：token → SharedSession
    sessions: Dict[str, SharedSession] = {}

    # 一个 owner 可能有多个分享：owner_session_id → {token1, token2, ...}
    owner_to_tokens: Dict[str, Set[str]] = {}

    # 反向映射（用于按 token 快速查找 owner）：token → owner_session_id
    token_to_owner: Dict[str, str] = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def get_instance(cls) -> "SharedSessionManager":
        return cls()

    def create_share(
            self,
            owner_session_id: str,
            host_id: int,
            permission: SharePermission = "read_only",
            ttl_minutes: int = 60,
    ) -> str:
        """创建一个新的分享会话，允许多次调用（生成多个 token）"""
        session = SharedSession(owner_session_id, host_id, permission, ttl_minutes)

        # 保存到主表
        self.sessions[session.token] = session

        # 更新 owner → tokens 映射
        if owner_session_id not in self.owner_to_tokens:
            self.owner_to_tokens[owner_session_id] = set()
        self.owner_to_tokens[owner_session_id].add(session.token)

        # 更新 token → owner 反向映射
        self.token_to_owner[session.token] = owner_session_id

        logger.info(
            f"🔗 创建分享会话: token={session.token}, "
            f"owner={owner_session_id}, permission={permission}, "
            f"ttl={ttl_minutes}min"
        )
        return session.token

    def get_session(self, token: str) -> Optional[SharedSession]:
        """获取有效的分享会话（未过期且 active）"""
        session = self.sessions.get(token)
        if session and session.active and not session.is_expired():
            return session
        return None

    def end_share_by_token(self, token: str) -> Optional[SharedSession]:
        """结束单个分享会话（通过 token）"""
        session = self.sessions.pop(token, None)
        if not session or not session.active:
            return None

        owner_id = session.owner_session_id

        # 从 owner 的 token 集合中移除
        owner_tokens = self.owner_to_tokens.get(owner_id, set())
        owner_tokens.discard(token)
        if not owner_tokens:
            self.owner_to_tokens.pop(owner_id, None)

        # 移除反向映射
        self.token_to_owner.pop(token, None)

        session.active = False
        logger.info(f"🛑 结束单个分享: token={token}, owner={owner_id}")
        return session

    def end_all_shares_by_owner(self, owner_session_id: str) -> List[SharedSession]:
        """结束某个 owner 的所有分享会话（通常在原始 SSH 断开时调用）"""
        tokens = self.owner_to_tokens.pop(owner_session_id, set())
        ended_sessions: List[SharedSession] = []

        for token in list(tokens):
            session = self.sessions.pop(token, None)
            if session and session.active:
                session.active = False
                self.token_to_owner.pop(token, None)
                ended_sessions.append(session)
                logger.info(f"🛑 Owner 断开，结束分享: token={token}")

        return ended_sessions

    def cleanup_expired_sessions(self) -> int:
        """（可选）手动清理过期会话，返回清理数量"""
        now = datetime.utcnow()
        expired_tokens = [
            token for token, sess in self.sessions.items()
            if not sess.active or sess.is_expired()
        ]

        for token in expired_tokens:
            session = self.sessions.pop(token, None)
            if session:
                owner_id = session.owner_session_id
                # 清理 owner_to_tokens
                owner_tokens = self.owner_to_tokens.get(owner_id, set())
                owner_tokens.discard(token)
                if not owner_tokens:
                    self.owner_to_tokens.pop(owner_id, None)
                # 清理反向映射
                self.token_to_owner.pop(token, None)
                logger.debug(f"🧹 清理过期分享: token={token}")

        return len(expired_tokens)
