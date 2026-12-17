# api/hosts.py
from fastapi import APIRouter, HTTPException, Depends
from datetime import datetime
from models import Host, Tag
from pydantic import BaseModel
from typing import List, Optional
from tortoise.transactions import in_transaction

router = APIRouter(prefix="/api/hosts", tags=["hosts"])


# ✅ 更新 Pydantic 模型：增加 tag_names
class HostCreate(BaseModel):
    name: str
    hostname: str
    port: int = 22
    username: str
    password: str | None = None
    ssh_key_id: int | None = None
    description: str | None = None
    enabled: bool = True
    tag_names: List[str] = []  # ✅ 新增：标签名称列表


class HostResponse(HostCreate):
    id: int
    created_at: datetime
    updated_at: datetime


@router.get("/", response_model=List[HostResponse])
async def list_hosts(tag: Optional[str] = None):
    """
    获取主机列表
    支持按标签过滤：?tag=dev
    """
    # 构建查询
    queryset = Host.all().prefetch_related('ssh_key', 'tags')
    if tag:
        tag_name = tag.strip().lower()
        queryset = queryset.filter(tags__name=tag_name)

    hosts = await queryset
    # ✅ 手动构建响应，注入 tag_names
    response = []
    for host in hosts:
        host_data = host.__dict__
        host_data['tag_names'] = [tag_obj.name for tag_obj in await host.tags.all()]  # 提取标签名
        response.append(HostResponse(**host_data))

    return response


@router.get("/{host_id}", response_model=HostResponse)
async def get_host(host_id: int):
    host = await Host.get_or_none(id=host_id).prefetch_related('ssh_key', 'tags')
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")
    return host


@router.post("/", response_model=HostResponse)
async def create_host(data: HostCreate):
    try:
        async with in_transaction() as conn:
            # 创建主机（先不关联 tags）
            host_data = data.dict(exclude_unset=True)
            tag_names = host_data.pop("tag_names", [])

            host = await Host.create(**host_data)

            # 处理标签：获取或创建，并关联
            if tag_names:
                tag_objs = []
                for name in tag_names:
                    tag_name = name.strip().lower()
                    if not tag_name:
                        continue
                    tag, _ = await Tag.get_or_create(
                        name=tag_name,
                        defaults={"description": f"Auto-created"}
                    )
                    tag_objs.append(tag)
                await host.tags.add(*tag_objs)  # 多对多关联

            return await Host.get(id=host.id).prefetch_related('ssh_key', 'tags')

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"创建失败: {str(e)}")


@router.put("/{host_id}", response_model=HostResponse)
async def update_host(host_id: int, data: HostCreate):
    host = await Host.get_or_none(id=host_id).prefetch_related('tags')
    if not host:
        raise HTTPException(status_code=404, detail="主机不存在")

    try:
        async with in_transaction() as conn:
            # 分离 tag_names
            update_data = data.dict(exclude_unset=True)
            tag_names = update_data.pop("tag_names", None)

            # 更新主机字段
            await host.update_from_dict(update_data)
            await host.save()

            # 更新标签（替换模式）
            if tag_names is not None:
                # 清除旧标签
                await host.tags.clear()
                # 重新关联新标签
                if tag_names:
                    tag_objs = []
                    for name in tag_names:
                        tag_name = name.strip().lower()
                        if not tag_name:
                            continue
                        tag, _ = await Tag.get_or_create(name=tag_name)
                        tag_objs.append(tag)
                    await host.tags.add(*tag_objs)

            # 返回完整数据
            return await Host.get(id=host.id).prefetch_related('ssh_key', 'tags')

    except Exception as e:
        raise HTTPException(status_code=400, detail=f"更新失败: {str(e)}")


@router.delete("/{host_id}")
async def delete_host(host_id: int):
    deleted = await Host.filter(id=host_id).delete()
    if not deleted:
        raise HTTPException(status_code=404, detail="主机不存在")
    return {"success": True}