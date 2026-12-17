# main.py
import logging
import os

import uvicorn
from fastapi import FastAPI
from contextlib import asynccontextmanager
from database import init_db, close_db
from config.configure_app import configure_logging, configure_cors
from config.settings import RECORDINGS_DIR

# 导入路由
from api import hosts, keys, sftp, connectiontest, ssh_share, recordings
from websocket import terminal_router

# 配置日志
configure_logging()
logger = logging.getLogger(__name__)


# 定义生命周期事件
@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时执行
    logger.info("🚀 开始启动应用...")
    os.makedirs(RECORDINGS_DIR, exist_ok=True)
    logger.info(f"📁 录像目录: {RECORDINGS_DIR}")
    await init_db()
    logger.info("✅ 数据库连接成功")
    yield
    # 关闭时执行
    await close_db()
    logger.info("👋 数据库连接已关闭")
    logger.info("_shutdown")


# 创建应用
app = FastAPI(title="SSH 终端网关", version="1.0", lifespan=lifespan)

# 配置中间件
configure_cors(app)

# 注册路由
app.include_router(hosts.router)
app.include_router(connectiontest.router)
app.include_router(ssh_share.router)
app.include_router(keys.router)
app.include_router(recordings.router)
app.include_router(terminal_router)
app.include_router(sftp.router)

if __name__ == "__main__":
    from config.settings import HOST, PORT

    uvicorn.run("main:app", host=HOST, port=PORT, reload=False)
