# CASSIE 应急疏散决策台（WorkSwarm 应用）

- 入口：`index.html`（meta 含 application-name/description/version/icon；`assets/app-icon.png` 256×256 PNG）
- 服务端：`app_server.py`（stdlib）——静态托管 + 把 `/api/*`、`/cassie/*` 同源代理到 CASSIE 后端；
  提供 `GET /_workswarm/status`、`POST /_workswarm/shutdown`（`Authorization: Bearer <WORKSWARM_STATUS_TOKEN>`）。
- 启动：`python app_server.py`（env：`WORKSWARM_APP_HOST/PORT`、`CASSIE_BACKEND`、`WORKSWARM_STATUS_TOKEN`、`WORKSWARM_INSTANCE_CONTEXT`）
- 依赖：先启动 CASSIE 后端（`docker compose up -d` 或 `uvicorn app.main:app`），应用通过同源代理访问，无跨域。
- AI 说明：决策由应用自身的 CASSIE 后端（openjiuwen ReAct/Workflow）完成，不占用 WorkSwarm NPC 会话，故不声明 `app-ai-roles.json`。
