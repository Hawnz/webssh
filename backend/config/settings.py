# config/settings.py
import os
from typing import List
import logging

# 数据库
DATABASE_URL = "sqlite://db.sqlite3"

# 服务监听
HOST = "0.0.0.0"
PORT = 8000

# 录像文件存储目录
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECORDINGS_DIR = os.path.join(BASE_DIR, "recordings")

# 日志级别（可选：DEBUG / INFO / WARNING / ERROR）
LOG_LEVEL = logging.INFO

# CORS 设置
CORS_ALLOW_ORIGINS: List[str] = ["*"]
CORS_ALLOW_METHODS: List[str] = ["*"]
CORS_ALLOW_HEADERS: List[str] = ["*"]

# 可扩展：生产环境示例（取消注释）
# if os.getenv("ENV") == "production":
#     CORS_ALLOW_ORIGINS = ["https://yourdomain.com"]
#     LOG_LEVEL = logging.WARNING