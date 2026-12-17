# database.py
from tortoise import Tortoise
from config.settings import DATABASE_URL


async def init_db():
    # 初始化 Tortoise ORM
    await Tortoise.init(
        db_url=DATABASE_URL,
        modules={'models': ['models']}  # 扫描 models.py
    )
    # 生成表（开发可用，生产建议用迁移工具）
    await Tortoise.generate_schemas()


async def close_db():
    await Tortoise.close_connections()