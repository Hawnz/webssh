# api/keys.py
from typing import Optional

from fastapi import APIRouter, HTTPException
from tortoise.exceptions import IntegrityError

from models import SSHKey
from pydantic import BaseModel
from datetime import datetime

router = APIRouter(prefix="/api/keys", tags=["keys"])


class SSHKeyCreate(BaseModel):
    name: str
    private_key: str
    public_key: Optional[str] = None
    passphrase: str = None


class SSHKeyResponse(SSHKeyCreate):
    id: int
    created_at: datetime


class SSHKeySummary(BaseModel):
    id: int
    name: str
    created_at: datetime


@router.get("/", response_model=list[SSHKeySummary])
async def list_keys():
    return await SSHKey.all().values("id", "name", "created_at")


@router.post("/", response_model=SSHKeyResponse)
async def create_key(data: SSHKeyCreate):
    try:
        key = await SSHKey.create(**data.dict(exclude_unset=True))
        return key
    except IntegrityError as e:
        if "name" in str(e).lower():
            raise HTTPException(
                status_code=400,
                detail="密钥名称已存在，请使用其他名称。"
            )
        else:
            raise HTTPException(
                status_code=400,
                detail="数据冲突，请检查输入。"
            )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/{key_id}", response_model=SSHKeyResponse)
async def get_key(key_id: int):
    key = await SSHKey.get_or_none(id=key_id)
    if not key:
        raise HTTPException(status_code=404, detail="密钥不存在")
    return key


@router.delete("/{key_id}", status_code=204)
async def delete_key(key_id: int):
    """
    删除指定的 SSH 密钥
    - 如果密钥不存在，返回 404
    - 删除成功返回 204（No Content）
    """
    key = await SSHKey.get_or_none(id=key_id)
    if not key:
        raise HTTPException(status_code=404, detail="密钥不存在")

    await key.delete()  # 删除数据库记录
    return  # 204 No Content
