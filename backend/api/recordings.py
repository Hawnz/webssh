# api/recordings.py
import os
from typing import List, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from datetime import datetime

from config.settings import RECORDINGS_DIR
from models import Recording, Host

router = APIRouter(prefix="/api/recordings", tags=["recordings"])


class RecordingResponse(BaseModel):
    id: int
    session_id: str
    host_id: Optional[int]
    host_name: Optional[str]
    filename: str
    size_bytes: int
    duration_seconds: float
    cols: int
    rows: int
    created_at: datetime

    class Config:
        from_attributes = True


@router.get("/", response_model=List[RecordingResponse])
async def list_recordings(
    host_id: Optional[int] = Query(None),
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """获取录像列表，支持按主机过滤和分页"""
    queryset = Recording.all().prefetch_related('host').order_by('-created_at')
    if host_id:
        queryset = queryset.filter(host_id=host_id)

    recordings = await queryset.offset(offset).limit(limit)

    result = []
    for r in recordings:
        result.append({
            "id": r.id,
            "session_id": r.session_id,
            "host_id": r.host_id,
            "host_name": r.host.name if r.host else None,
            "filename": r.filename,
            "size_bytes": r.size_bytes,
            "duration_seconds": r.duration_seconds,
            "cols": r.cols,
            "rows": r.rows,
            "created_at": r.created_at,
        })
    return result


@router.get("/{recording_id}", response_model=RecordingResponse)
async def get_recording(recording_id: int):
    """获取单个录像元数据"""
    recording = await Recording.get_or_none(id=recording_id).prefetch_related('host')
    if not recording:
        raise HTTPException(status_code=404, detail="录像不存在")

    return {
        "id": recording.id,
        "session_id": recording.session_id,
        "host_id": recording.host_id,
        "host_name": recording.host.name if recording.host else None,
        "filename": recording.filename,
        "size_bytes": recording.size_bytes,
        "duration_seconds": recording.duration_seconds,
        "cols": recording.cols,
        "rows": recording.rows,
        "created_at": recording.created_at,
    }


@router.get("/{recording_id}/cast")
async def get_recording_cast(recording_id: int):
    """获取 asciinema cast 文件内容"""
    recording = await Recording.get_or_none(id=recording_id)
    if not recording:
        raise HTTPException(status_code=404, detail="录像不存在")

    file_path = os.path.join(RECORDINGS_DIR, recording.filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="录像文件已丢失")

    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    return {"content": content}


@router.delete("/{recording_id}")
async def delete_recording(recording_id: int):
    """删除录像及文件"""
    recording = await Recording.get_or_none(id=recording_id)
    if not recording:
        raise HTTPException(status_code=404, detail="录像不存在")

    file_path = os.path.join(RECORDINGS_DIR, recording.filename)
    if os.path.exists(file_path):
        try:
            os.remove(file_path)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"删除文件失败: {e}")

    await recording.delete()
    return {"success": True}
