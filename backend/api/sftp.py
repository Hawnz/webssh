# api/sftp.py
import asyncio
import os
import posixpath
from typing import Dict, Any

from fastapi import APIRouter, Query, HTTPException, UploadFile, File, Request
from starlette.responses import StreamingResponse, JSONResponse
from models import Host
from services.sftp_service import open_sftp_session, close_sftp_session, SFTPError

router = APIRouter(prefix="/api/sftp", tags=["sftp"])


@router.get("/list")
async def list_directory(
        host_id: int = Query(..., gt=0),
        path: str = Query("/", max_length=1024)  # 允许更长路径
):
    host = await Host.get_or_none(id=host_id)
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")

    sftp, ssh = None, None
    try:
        sftp, ssh = await open_sftp_session(host)

        def _list_sync():
            items = []
            for attr in sftp.listdir_attr(path):  # ← 直接使用原始 path
                mode = attr.st_mode
                is_dir = (mode & 0o170000) == 0o040000
                items.append({
                    "name": attr.filename,
                    "type": "dir" if is_dir else "file",
                    "size": attr.st_size if not is_dir else 0,
                    "mtime": int(attr.st_mtime),
                })
            return sorted(items, key=lambda x: (x["type"] != "dir", x["name"].lower()))

        loop = asyncio.get_event_loop()
        result = await loop.run_in_executor(None, _list_sync)
        return result

    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="路径不存在")
    except PermissionError:
        raise HTTPException(status_code=403, detail="无访问权限")
    except SFTPError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        # 捕获 Paramiko 的其他权限/IO 错误
        if "Permission denied" in str(e):
            raise HTTPException(status_code=403, detail="无访问权限")
        raise HTTPException(status_code=500, detail=f"操作失败: {str(e)}")
    finally:
        if sftp and ssh:
            await close_sftp_session(sftp, ssh)


@router.get("/download")
async def download_file(
        host_id: int = Query(..., gt=0),
        path: str = Query(..., max_length=1024)
):
    host = await Host.get_or_none(id=host_id)
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")

    sftp, ssh = None, None
    try:
        sftp, ssh = await open_sftp_session(host)

        # 验证是否为文件（可选，也可直接尝试下载）
        try:
            attr = sftp.stat(path)
            if (attr.st_mode & 0o170000) == 0o040000:
                raise HTTPException(status_code=400, detail="不能下载目录")
        except FileNotFoundError:
            raise HTTPException(status_code=404, detail="文件不存在")
        except PermissionError:
            raise HTTPException(status_code=403, detail="无读取权限")

        filename = os.path.basename(path)

        async def file_iterator():
            try:
                with sftp.file(path, 'rb') as f:  # ← 原始 path
                    while True:
                        chunk = await asyncio.get_event_loop().run_in_executor(None, f.read, 65536)
                        if not chunk:
                            break
                        yield chunk
            finally:
                await close_sftp_session(sftp, ssh)

        return StreamingResponse(
            file_iterator(),
            media_type="application/octet-stream",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'}
        )

    except PermissionError:
        if sftp and ssh:
            await close_sftp_session(sftp, ssh)
        raise HTTPException(status_code=403, detail="无读取权限")
    except SFTPError as e:
        if sftp and ssh:
            await close_sftp_session(sftp, ssh)
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        if "Permission denied" in str(e):
            raise HTTPException(status_code=403, detail="无读取权限")
        raise HTTPException(status_code=500, detail=f"下载失败: {str(e)}")


@router.post("/upload")
async def upload_file(
        host_id: int,
        remote_path: str = Query(..., max_length=1024),  # 如 "/tmp" 或 "~"
        file: UploadFile = File(...)
):
    if not file.filename:
        raise HTTPException(status_code=400, detail="文件名不能为空")

    host = await Host.get_or_none(id=host_id)
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")

    sftp, ssh = None, None
    try:
        sftp, ssh = await open_sftp_session(host)

        def _upload_sync():
            # 构造完整远程路径（remote_path + filename）
            remote_file_path = os.path.join(remote_path, file.filename)
            with sftp.file(remote_file_path, 'wb') as f:
                while True:
                    chunk = file.file.read(65536)
                    if not chunk:
                        break
                    f.write(chunk)
            return remote_file_path

        loop = asyncio.get_event_loop()
        remote_path_result = await loop.run_in_executor(None, _upload_sync)
        return {"success": True, "remote_path": remote_path_result}

    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="目标目录不存在")
    except PermissionError:
        raise HTTPException(status_code=403, detail="无写入权限")
    except SFTPError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        if "Permission denied" in str(e):
            raise HTTPException(status_code=403, detail="无写入权限")
        raise HTTPException(status_code=500, detail=f"上传失败: {str(e)}")
    finally:
        if sftp and ssh:
            await close_sftp_session(sftp, ssh)