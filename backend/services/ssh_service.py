# services/ssh_service.py
import paramiko
import asyncio
import json
import logging
from fastapi.websockets import WebSocket
from typing import Optional

from services.ssh_service_registry import register_ssh_service, unregister_ssh_service
from services.shared_session import SharedSessionManager
from services.recorder import CastRecorder

logger = logging.getLogger(__name__)


class SSHService:
    def __init__(self, websocket: WebSocket, session_id: str, host_id: Optional[int] = None, cols: int = 80, rows: int = 24):
        self.websocket = websocket
        self.session_id = session_id
        self.host_id = host_id
        self.ssh_client: Optional[paramiko.SSHClient] = None
        self.channel = None
        self.connected = False
        self.recorder: Optional[CastRecorder] = None
        self.cols = cols
        self.rows = rows
        register_ssh_service(session_id, self)

    async def broadcast_output(self, data: bytes):
        """向所有共享会话的 viewers 广播原始字节输出（支持多分享）"""
        manager = SharedSessionManager.get_instance()
        tokens = manager.owner_to_tokens.get(self.session_id, set())

        for token in list(tokens):  # 转为 list 防止迭代时修改
            shared_session = manager.sessions.get(token)
            if not shared_session or not shared_session.active or shared_session.is_expired():
                continue

            dead_viewers = []
            for ws in list(shared_session.viewers):  # 再次转 list 防并发问题
                try:
                    await ws.send_bytes(data)
                except Exception as e:
                    logger.debug(f"向 viewer 发送输出失败 (token={token}): {e}")
                    dead_viewers.append(ws)

            # 清理断开的 viewer
            for ws in dead_viewers:
                shared_session.remove_viewer(ws)

    async def connect(self, host: str, port: int, user: str, password: str = None, pkey=None):
        self.ssh_client = paramiko.SSHClient()
        self.ssh_client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(
                None,
                lambda: self.ssh_client.connect(
                    hostname=host,
                    username=user,
                    password=password,
                    pkey=pkey,
                    port=port,
                    timeout=10,
                    banner_timeout=20,
                    allow_agent=False,
                    look_for_keys=False
                )
            )

            transport = self.ssh_client.get_transport()
            self.channel = transport.open_session()
            self.channel.setblocking(0)
            self.channel.get_pty(term="xterm-256color", width=self.cols, height=self.rows)
            self.channel.invoke_shell()

            # 启动录像
            self.recorder = CastRecorder(
                session_id=self.session_id,
                host_id=self.host_id,
                cols=self.cols,
                rows=self.rows,
            )
            await self.recorder.start()

            self.connected = True
            logger.info(f"✅ SSH 已连接: {user}@{host} | Session-ID: {self.session_id}")

            asyncio.create_task(self._read_ssh_output())

        except Exception as e:
            error_msg = f"SSH 连接失败: {str(e)}"
            logger.error(f"{error_msg} | Session-ID: {self.session_id}")
            await self._send_error(error_msg)
            await self.disconnect()

    async def _read_ssh_output(self):
        while self.connected and self.channel and not self.channel.closed:
            try:
                if self.channel.recv_ready():
                    data = self.channel.recv(4096)
                    if data:
                        await self.websocket.send_bytes(data)
                        await self.broadcast_output(data)
                        if self.recorder:
                            self.recorder.write_output(data)
                else:
                    await asyncio.sleep(0.01)
            except (OSError, EOFError):
                break
            except Exception as e:
                logger.error(f"读取 SSH 输出错误: {e} | Session-ID: {self.session_id}")
                break
        await self.disconnect()

    async def send_input_bytes(self, data: bytes):
        if self.connected and self.channel and not self.channel.closed:
            try:
                self.channel.send(data)
            except Exception as e:
                logger.error(f"发送终端输入失败: {e} | Session-ID: {self.session_id}")
                await self.disconnect()

    async def send_input(self, data: str):
        await self.send_input_bytes(data.encode('utf-8'))

    async def resize(self, cols: int, rows: int):
        if self.connected and self.channel and not self.channel.closed:
            try:
                self.channel.resize_pty(width=cols, height=rows)
                self.cols = cols
                self.rows = rows
                if self.recorder:
                    self.recorder.cols = cols
                    self.recorder.rows = rows
            except Exception as e:
                logger.error(f"调整终端大小失败: {e} | Session-ID: {self.session_id}")

    async def _send_error(self, message: str):
        if self.websocket.client_state == WebSocket.STATE_CONNECTED:
            await self.websocket.send_text(
                json.dumps({"type": "error", "content": message})
            )

    async def disconnect(self):
        self.connected = False

        if self.channel:
            try:
                self.channel.close()
            except Exception:
                pass

        if self.ssh_client:
            try:
                self.ssh_client.close()
            except Exception:
                pass

        # 停止录像
        if self.recorder:
            try:
                await self.recorder.stop()
            except Exception as e:
                logger.error(f"停止录像失败: {e}")
            self.recorder = None

        unregister_ssh_service(self.session_id)

        logger.info(f"🚪 SSH 连接已关闭 | Session-ID: {self.session_id}")

        try:
            if self.websocket.client_state == WebSocket.STATE_CONNECTED:
                await self.websocket.send_text(
                    json.dumps({"type": "close", "content": "SSH 会话已结束"})
                )
                await self.websocket.close()
        except Exception as e:
            logger.debug(f"WebSocket 关闭时异常（可忽略）: {e}")
