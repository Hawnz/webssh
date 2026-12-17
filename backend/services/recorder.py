# services/recorder.py
import json
import os
import time
import logging
from datetime import datetime
from typing import Optional

from config.settings import RECORDINGS_DIR
from models import Recording

logger = logging.getLogger(__name__)


class CastRecorder:
    """Asciinema cast 格式录像器

    格式说明：
        第一行：{"version": 2, "width": 80, "height": 24}
        后续每行：[time_delta, "o", "output_text"]
    """

    def __init__(self, session_id: str, host_id: Optional[int], cols: int = 80, rows: int = 24):
        self.session_id = session_id
        self.host_id = host_id
        self.cols = cols
        self.rows = rows
        self.start_time: Optional[float] = None
        self.file_path: Optional[str] = None
        self.file = None
        self.recording_id: Optional[int] = None
        self.header_written = False

    async def start(self):
        """创建录像文件和数据库记录"""
        timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        filename = f"{self.session_id}_{timestamp}.cast"
        self.file_path = os.path.join(RECORDINGS_DIR, filename)

        try:
            self.file = open(self.file_path, "w", encoding="utf-8", buffering=1)
            self.start_time = time.monotonic()

            # 创建数据库记录（尺寸会在首帧输出前按实际终端更新）
            recording = await Recording.create(
                session_id=self.session_id,
                host_id=self.host_id,
                filename=filename,
                size_bytes=0,
                duration_seconds=0.0,
                cols=self.cols,
                rows=self.rows,
            )
            self.recording_id = recording.id
            logger.info(f"🎬 开始录像: {filename} | Session: {self.session_id}")
        except Exception as e:
            logger.error(f"创建录像文件失败: {e}")
            self.file = None

    def _write_header(self):
        """懒写入 cast 文件头，确保使用最新终端尺寸"""
        if self.header_written or not self.file:
            return
        header = json.dumps({"version": 2, "width": self.cols, "height": self.rows})
        self.file.write(header + "\n")
        self.header_written = True

    def write_output(self, data: bytes):
        """写入 SSH 输出到 cast 文件"""
        if not self.file or not self.start_time:
            return

        try:
            # 将字节按 utf-8 解码，丢失无法解析的字符
            text = data.decode("utf-8", errors="replace")
            if not text:
                return

            self._write_header()
            elapsed = time.monotonic() - self.start_time
            event = [round(elapsed, 6), "o", text]
            self.file.write(json.dumps(event, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"写入录像失败: {e}")

    async def update_size(self):
        """更新文件大小、时长和最终终端尺寸"""
        if not self.file_path or not self.recording_id:
            return

        try:
            size = os.path.getsize(self.file_path)
            duration = 0.0
            if self.start_time:
                duration = time.monotonic() - self.start_time

            await Recording.filter(id=self.recording_id).update(
                size_bytes=size,
                duration_seconds=round(duration, 3),
                cols=self.cols,
                rows=self.rows,
            )
        except Exception as e:
            logger.error(f"更新录像元数据失败: {e}")

    async def stop(self):
        """关闭录像文件并更新数据库"""
        if self.file:
            try:
                self.file.close()
                await self.update_size()
                logger.info(f"🛑 录像结束: {self.file_path} | ID: {self.recording_id}")
            except Exception as e:
                logger.error(f"关闭录像失败: {e}")
            finally:
                self.file = None
