# WebSSH 终端网关

一个基于 Web 的 SSH 终端工具：在浏览器里直接连接远程 Linux 服务器，支持多会话标签、主机与密钥管理、SFTP 文件传输、会话录像回放，以及带权限控制的会话分享。

后端通过 Paramiko 建立真实 SSH 连接，再用 WebSocket 把终端输出以二进制帧推送到前端；前端用 xterm.js 渲染，输入、窗口尺寸变化通过同一通道回传。

## 功能特性

- **Web 终端**：xterm.js 渲染，WebSocket 与后端 SSH 会话双向收发，支持窗口自适应（resize）
- **多会话标签**：同一页面同时连接多台主机，标签切换、单独关闭
- **主机管理**：新增/编辑/删除主机，支持密码或密钥认证、标签（Tag）分类筛选、连接前测试连通性
- **密钥管理**：上传/保存 SSH 私钥（Base64 存储），支持带 passphrase 的私钥
- **SFTP 文件管理**：目录浏览、文件下载、上传（需先连接一个终端会话）
- **会话录像**：自动记录终端输出为 asciinema v2 `.cast` 文件，同时写入数据库记录
- **会话回放**：基于 asciinema-player 在网页内回放历史录像
- **会话分享**：为当前 SSH 会话生成带 token 的分享链接，可选「只读 / 读写」权限与有效期（1~1440 分钟）
- **主题切换**：亮色/暗色主题，偏好保存在 localStorage

## 技术栈

**后端**

| 类别 | 选型 |
| --- | --- |
| 语言 / 运行时 | Python 3.10+（推荐 3.12） |
| Web 框架 | FastAPI 0.119 + Uvicorn 0.38 |
| SSH | Paramiko 4（终端会话、SFTP）、asyncssh |
| ORM / 数据库 | Tortoise ORM 0.25 + SQLite（aiosqlite） |
| 实时通信 | WebSocket（Starlette / websockets） |
| 录像格式 | asciinema cast v2 |

**前端**

| 类别 | 选型 |
| --- | --- |
| 框架 | Vue 3.5 + TypeScript |
| 构建 | Vite 7、vue-tsc |
| 状态 / 路由 | Pinia 3、Vue Router 4 |
| 终端 | @xterm/xterm 5 + @xterm/addon-fit |
| 录像回放 | asciinema-player 3 |
| 其他 | vue-sonner（消息提示）、file-icons-js（文件图标）、Font Awesome（CDN 图标） |

## 目录结构

```
webssh/
├── backend/                 # FastAPI 后端
│   ├── main.py              # 应用入口，注册路由与生命周期
│   ├── config/              # settings.py（配置）、configure_app.py（日志/CORS）
│   ├── api/                 # hosts / keys / sftp / recordings / ssh_share / connectiontest
│   ├── websocket/           # terminal_ws.py（/ws/ssh/{id}、/ws/share/{token}）
│   ├── services/            # ssh_service、sftp_service、recorder、shared_session
│   ├── models.py            # Host / Tag / SSHKey / Recording 模型
│   ├── database.py          # Tortoise 初始化（自动建表）
│   └── requirements.txt
├── front/                   # Vue 3 前端
│   ├── src/components/      # Sidebar、HostList、TerminalMain、SftpPanel、Playback 等
│   ├── src/views/           # TerminalView.vue
│   ├── src/stores/          # terminalStore.ts（Pinia）
│   ├── src/utils/ssh.ts     # WebSocket 终端连接封装
│   └── vite.config.ts       # /api、/ws 代理到后端
└── package.ps1              # 一键打包前后端为 zip
```

## 环境要求

- **Python ≥ 3.10**（`requirements.txt` 中 `click==8.3.0`、`typing_extensions==4.15.0` 等要求 3.10+，代码中也使用了 `str | None` 语法）
- **Node.js `^20.19.0 || >=22.12.0`**（见 `front/package.json` 的 `engines`）
- 包管理器：前端仓库带 `pnpm-lock.yaml`，推荐 pnpm；未安装 pnpm 时用 npm 亦可
- 浏览器需能访问 cdnjs（`front/index.html` 从 CDN 加载 Font Awesome 图标）

## 启动方式

### 1. 后端

```powershell
cd d:\treacode\webssh\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py
```

- 服务地址：`http://localhost:8000`，接口文档 `http://localhost:8000/docs`
- 首次启动会自动创建 SQLite 数据库 `backend/db.sqlite3` 与录像目录 `backend/recordings/`，无需手动迁移
- 成功标志：日志依次输出 `🚀 开始启动应用...`、`✅ 数据库连接成功`、`Uvicorn running on http://0.0.0.0:8000`

> 必须在 `backend` 目录内启动：代码使用 `from database import ...` 这类绝对导入，且 `DATABASE_URL = "sqlite://db.sqlite3"` 为相对路径。

启动后通过页面侧的「添加主机」录入服务器信息即可。

### 2. 前端

```powershell
cd d:\treacode\webssh\front
pnpm install        # 或用 npm install
pnpm dev            # 或用 npm run dev
```

- 开发地址：`http://localhost:5173`
- Vite 会把 `/api` 与 `/ws`（含 WebSocket）代理到 `http://localhost:8000`，因此前端无需配置后端地址
- Vite 默认只监听 `localhost`（Windows 上解析为 `::1`），用 `127.0.0.1:5173` 可能无法访问；需要固定地址可在 `vite.config.ts` 的 `server` 中加 `host: '127.0.0.1'`

### 3. 生产构建

```powershell
cd d:\treacode\webssh\front
pnpm build          # 产物输出到 front/dist
```

根目录的 `package.ps1` 会构建前端并清理后端缓存，然后输出两个压缩包：

```powershell
cd d:\treacode\webssh
.\package.ps1
# 产物：dist_packages\front.zip（dist 内容）、dist_packages\backend.zip（已剔除 .venv / recordings / __pycache__）
```

## 主要配置

配置集中在 `backend/config/settings.py`：

| 配置项 | 默认值 | 说明 |
| --- | --- | --- |
| `DATABASE_URL` | `sqlite://db.sqlite3` | 数据库连接串（相对于启动目录） |
| `HOST` / `PORT` | `0.0.0.0` / `8000` | 服务监听地址与端口 |
| `RECORDINGS_DIR` | `backend/recordings` | 录像文件存放目录 |
| `LOG_LEVEL` | `INFO` | 日志级别 |
| `CORS_ALLOW_ORIGINS` | `["*"]` | 跨域来源，生产环境应改为具体域名 |

## 接口一览

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET/POST | `/api/hosts/` | 主机列表（支持 `?tag=` 过滤）/ 新建主机 |
| GET/PUT/DELETE | `/api/hosts/{host_id}` | 主机详情 / 更新 / 删除 |
| POST | `/api/hosts/test-connection` | 测试 SSH 连通性 |
| GET/POST | `/api/keys/` | 密钥列表 / 新增密钥 |
| GET/DELETE | `/api/keys/{key_id}` | 密钥详情 / 删除 |
| GET | `/api/sftp/list` | 列出远程目录 |
| GET | `/api/sftp/download` | 下载远程文件 |
| POST | `/api/sftp/upload` | 上传文件 |
| GET | `/api/recordings/` | 录像列表（按主机过滤、分页） |
| GET | `/api/recordings/{id}/cast` | 获取 cast 文件（供回放） |
| DELETE | `/api/recordings/{id}` | 删除录像 |
| POST | `/api/ssh/{host_id}/share` | 创建会话分享（权限 + 有效期） |
| DELETE | `/api/ssh/share/{token}` | 结束分享 |
| WS | `/ws/ssh/{host_id}` | 终端主通道（`session_id`、`cols`、`rows` 参数） |
| WS | `/ws/share/{token}` | 共享会话观众通道 |

## 注意事项

- **无鉴权**：项目未实现登录与权限体系，默认仅适合内网或个人环境使用，请勿直接暴露到公网。
- **凭据存储**：主机密码与私钥目前以明文 / Base64 形式保存在 SQLite 中，生产使用前建议接入加密存储。
- **依赖安装慢**：可加镜像源，例如 `pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple`。
- **pnpm 未安装**：`npm i -g pnpm`，或直接用 npm 安装与启动。
- **录像文件**：位于 `backend/recordings/*.cast`，删除数据库记录时对应文件也会被清理；备份时请两者一起备份。
