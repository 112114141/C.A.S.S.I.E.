# CASSIE 应急疏散决策台（WorkSwarm 应用）

- **前端**：内置 `web/`（Vite 预构建 dist），由应用服务端直接托管，浏览器打开即 CASSIE 界面（不再用 iframe 壳子）。
- **服务端**：`app_server.py`（`scripts/app_server.py` 同源，仅 Python 标准库）
  - 托管 `web/` 静态资源；`/api/*` 同源代理到 CASSIE 后端（默认 `http://127.0.0.1:8000`）。
  - **启动时自动拉起本机后端**：自动发现仓库 `backend/` 及其 `.venv` 解释器，子进程启动
    `uvicorn app.main:app`，并轮询 `/api/health` 就绪（约 2–5s）。已验证：应用起来后 `/api/health` 返回 200。
  - 生命周期接口：`GET /_workswarm/status`、`POST /_workswarm/shutdown`（`Authorization: Bearer <WORKSWARM_STATUS_TOKEN>`）。
- **环境变量**：`WORKSWARM_APP_HOST/PORT`、`CASSIE_BACKEND`、`CASSIE_AUTOSTART`（默认 1）、
  `CASSIE_BACKEND_DIR`、`CASSIE_PYTHON`、`WORKSWARM_STATUS_TOKEN`、`WORKSWARM_INSTANCE_CONTEXT`。
- **启动**：`python app_server.py`。
- **可用性说明（如实）**：
  - 本机有仓库 `backend/` 及其 `.venv` 时：**开箱即用**，应用自动拉起后端并出真实界面与数据。
  - 后端在别处/公网时：设 `CASSIE_BACKEND=http://<host>:8000`，应用只做同源代理。
  - 纯裸机（既无本机 backend、也无公网后端）：界面能打开，但数据未连接（`/api` 502），需按上一条指定后端。
  - 应用服务端仅依赖 Python 标准库、无需 npm；**后端依赖**见仓库 `backend/requirements.txt`。
- AI 说明：决策由应用自身的 CASSIE 后端（openjiuwen ReAct/Workflow）完成，不占用 WorkSwarm NPC 会话，故不声明 `app-ai-roles.json`。
