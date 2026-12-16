# 部署说明

> 团队：四校联盟CASSIE ｜ 作品：C.A.S.S.I.E. ｜ 版本：0.6.0-day6 ｜ 更新：2026-12-11

## 1. 项目简介

C.A.S.S.I.E. 是面向校园高层教学楼的应急疏散中央自主决策 DEMO：由 openjiuwen 的 ReActAgent / WorkflowAgent
驱动「感知 → 威胁评估 → 路径规划 → 防踩踏分流 → 风险分级 → 人工确认 → 广播下发」全链路，
高风险场景强制人工确认，全过程 SSE 实时可视化，并带 SQLite 四层记忆与演练自演进。

- 场景：应急管理大学致远楼（12 层，1–4 层按图纸精建，5–10 层同构 4F，11–12 层简化）
- 两个演示场景：1F 合教二火灾（低风险 → 自动下发）、2F 机房火灾（高风险 → 人工确认）
- 前端与后端**同端口**（后端 StaticFiles 托管 `frontend/dist`），只有一个 8000 端口要开

## 2. 环境依赖与版本要求

| 组件 | 版本（实测） | 说明 |
| --- | --- | --- |
| Python | 3.12.10 | 后端运行环境（≥3.10） |
| Node.js / npm | 22 / 10.9 | 仅构建前端需要（Docker 镜像内自动构建） |
| openjiuwen | **0.1.22** | 固定版本，见 `backend/requirements.txt` |
| Docker（可选） | Docker Desktop 4.102 / engine 29.10 | 一键部署用 |
| 浏览器 | Chrome / Edge 最新 | 3D 需 WebGL；不可用时自动降级 2D |
| LLM（可选） | OpenAI 兼容网关 | 不配也能跑（默认 `CASSIE_NO_LLM=true`） |

## 3. 配置项

配置来源：`backend/.env`（本地开发）或环境变量 `CASSIE_*`（容器/生产，优先级更高）。
`backend/app/config.py` 只读这两处，**不读宿主机的 `MODEL_NAME` 等通用变量**，避免串号。

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `CASSIE_NO_LLM` | `true` | `true` = 走确定性引擎（WorkflowAgent/规则），无需任何模型服务 |
| `CASSIE_ENGINE` | `auto` | `auto` / `react` / `workflow` / `rule` |
| `CASSIE_MODEL_PROVIDER` | `openai` | OpenAI 兼容 provider |
| `CASSIE_API_BASE` | — | 形如 `http://127.0.0.1:8330/v1` |
| `CASSIE_API_KEY` | — | 网关 key（`.env` 已 gitignore，勿提交） |
| `CASSIE_MODEL_NAME` | — | 如 `deepseek-v4.1-flash-1017` |
| `CASSIE_LLM_SSL_VERIFY` | `false` | 内网/自签证书网关置 `false` |
| `CASSIE_PORT` | `8000` | 服务端口 |
| `CASSIE_DB_PATH` | `backend/app/data/cassie_memory.db` | SQLite 记忆库路径（容器指到 `/data/...`） |

LLM 是否生效可查：`curl http://127.0.0.1:8000/api/health` → `llm_ok`；实际用的引擎查 `/api/engine`。

## 4. 部署及启动步骤

### 4.1 获取源码

```bash
git clone <本仓库地址> cassie-demo && cd cassie-demo
```

### 4.2 准备 Python 环境

```bash
# 方式 A：标准 venv（推荐，Windows 示例）
cd backend
python -m venv .venv
.venv\Scripts\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

# 方式 B：uv（更快，可选）
uv venv .venv && uv pip install -r requirements.txt
```

### 4.3 构建前端（源码方式必需）

```bash
cd frontend
npm ci            # 或 npm install
npm run build     # 产物 frontend/dist，由后端托管
```

> 构建成功的标志是输出 `✓ built in xxx ms`。`npm run build` 在 Windows 上可能因警告返回退出码 1，
> 以日志中的 `built in` 为准。

### 4.4 配置环境变量（可选）

把 `backend/.env.example` 复制为 `backend/.env`，按需填写模型网关；**不填就保持 `NO_LLM=true`**。

```ini
MODEL_PROVIDER=openai
API_BASE=http://127.0.0.1:8330/v1
API_KEY=sk-xxxx
MODEL_NAME=deepseek-v4.1-flash-1017
LLM_SSL_VERIFY=false
NO_LLM=false
PORT=8000
```

### 4.5 启动后端服务

```bash
cd backend
.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
# 启动日志：[CASSIE] version=0.6.0-day6 engine=auto agents=2 tools=9
```

### 4.6 访问前端

浏览器打开 **http://127.0.0.1:8000/**（前端已由后端托管，不需要另起 5173）。

健康检查：`curl http://127.0.0.1:8000/api/health`

### 4.7 Docker 部署（推荐给评委）

```bash
# 仓库根目录
docker compose up -d --build          # 首次构建约 3–10 分钟（拉镜像 + pip 装依赖）
# 打开 http://127.0.0.1:8000/
docker compose logs -f cassie         # 看启动日志
docker compose down                   # 停止（保留记忆卷）
docker compose down -v                # 停止并清空记忆卷
```

- 镜像为多阶段构建：Node 阶段产出 `dist`，Python 阶段装依赖并把 `dist` 放到 `/repo/frontend/dist`；
- 容器默认 `CASSIE_NO_LLM=true`，**开箱即跑**；接真模型时导出环境变量再起：

```bash
export CASSIE_NO_LLM=false CASSIE_API_BASE=... CASSIE_API_KEY=... CASSIE_MODEL_NAME=...
docker compose up -d
```

- 记忆库持久化在命名卷 `cassie_data`（挂到 `/data`），场所数据 `venue_school.json` 留在镜像内，不会被卷遮蔽；
- 构建阶段若拉不到 Docker Hub，可在 Docker Desktop 配置 `registry-mirrors`（本项目实测用
  `https://docker.1panel.live` 生效）。

## 5. 核心功能使用说明

### 5.1 使用入口

http://127.0.0.1:8000/ —— 左侧可视化（3D 单层聚焦 / 3D 分层展开 / 2D 平面），右侧决策面板，下方 Agent 轨迹。

### 5.2 体验流程（建议 3 分钟）

1. **场景 A（低风险）**：点「场景 A · 1F 合教二火灾」→ 轨迹逐步出现（组件徽章标 ReActAgent/WorkflowAgent）→
   事件卡片出现「引擎 react · 工具调用 6 · 模型调用 7」→ 疏散方案三选一对比 → 广播文案 + 语音重播。
2. **场景 B（高风险）**：点「场景 B · 2F 机房火灾」→ 状态灯转 `emergency` → 弹窗三方案对比 → 点「确认下发」
   或「采用所选方案（备选 1/2）」→ 状态灯 `recovering` → 轨迹续播到广播。
3. **演练自演进**：点「运行演练（3 轮）」→ 3 轮不同人流的利用率明细 → 演进前后柱状对比 → 演进日志与回滚原因。
4. **视图切换**：3D 单层 / 3D 分层 / 2D 平面；2D 为**上北下南**，出口利用率标在楼外。

### 5.3 预设示例输入

`GET /api/demo/examples` 返回两组（前端按钮已内置）：

| 场景 | 楼层 | 点位 | severity | crowd_scale | floors |
| --- | --- | --- | --- | --- | --- |
| A 低风险 | 1F 合教二 | (8.75, 9.5) | 0.35 | 1.0 | [1,2] |
| B 高风险 | 2F 机房 | (23.7, 19.0) | 0.75 | 1.0 | [2,3] |

### 5.4 主要 API

```bash
# 健康 / 引擎
curl http://127.0.0.1:8000/api/health
curl http://127.0.0.1:8000/api/engine

# 建事件（低风险，自动下发）
curl -X POST http://127.0.0.1:8000/api/events -H "Content-Type: application/json" \
  -d "{\"venue_id\":\"venue_school\",\"type\":\"fire\",\"floor\":1,\"x\":8.75,\"y\":9.5,\"severity\":0.35,\"crowd_scale\":1.0,\"floors\":[1,2]}"

# 看轨迹（SSE）/ 详情 / 日志 / 历史 / 状态
curl -N "http://127.0.0.1:8000/api/events/<id>/stream?follow=1"
curl http://127.0.0.1:8000/api/events/<id>
curl http://127.0.0.1:8000/api/events/<id>/logs
curl http://127.0.0.1:8000/api/history
curl http://127.0.0.1:8000/api/status

# 确认（高风险）
curl -X POST http://127.0.0.1:8000/api/events/<id>/confirm -H "Content-Type: application/json" \
  -d "{\"action\":\"approve\",\"operator\":\"值班员-01\",\"plan_id\":\"main\"}"

# 自演进演练
curl -X POST http://127.0.0.1:8000/api/drills -H "Content-Type: application/json" \
  -d "{\"venue_id\":\"venue_school\",\"rounds\":3,\"floor\":3,\"x\":8.75,\"y\":9.5,\"type\":\"fire\",\"severity\":0.6}"
```

## 6. 示例数据

- `backend/app/data/venue_school.json`：12 层 / 500 节点 / 527 边 / 204 区域 / 4771 人；
  出口仅 1F 4 组（北门 480、大厅正门 400、东门 80、南门 80 人/分）；每层带 `detail_level`、`simplified`、
  `detail_note`、`fire_load_kg`、`nodes/edges/areas/hazards`。
- 由 `backend/app/data/gen_venue_from_plans.py` 从 1F–4F 图纸派生（房间带/走廊带交替），
  **真实图纸不入库**，仅提交派生 JSON；提取过程与字段说明见 `docs/floorplan_extraction.md`。
- 记忆库 `cassie_memory.db` 由程序首次启动自动创建（`raw_logs` / `event_summaries` / `structured_decisions` /
  `venue_profiles` / `audit`），删除后重建即可清空历史。

## 7. 稳定性与体验保障

- **LLM 不可用** → 三级降级（ReActAgent → WorkflowAgent → 规则），数值不减；`/api/engine` 可看出降级原因。
- **前端 3D 不可用** → `SceneBoundary` 捕获错误 + `webglAvailable()` 探测，自动提示切 2D。
- **SSE 断线** → `follow=1` 重连会重放已产生轨迹。
- **人工确认超时** → 300s 后 `expired`，状态灯回 `standby`，不会永久挂起。
- **重复事件串号** → workflow/agent 唯一 id + 跑完释放，工具注册 `refresh=True`。
- **自测**：`cd backend && .venv\Scripts\python.exe -m pytest -q` → 37 passed, 1 skipped（约 11s）；
  真机 LLM 链路 `CASSIE_LIVE_LLM=1` 单独跑。

## 8. 常见问题

| 现象 | 原因 / 处理 |
| --- | --- |
| 页面空白、控制台 404 | 没构建前端：`cd frontend && npm run build`，产物应在 `frontend/dist` |
| `npm run build` 退出码 1 | 多为 stderr 警告，看日志里是否有 `✓ built in` |
| 事件一直 running 无轨迹 | 看 `docker compose logs` / uvicorn 日志；若 LLM 慢，等 10–20s；`/api/engine` 看 `llm_error` |
| 轨迹只有 3 步、组件徽章缺失 | 旧版本资源表串号问题，确认使用 0.6.0-day6 及以后（唯一 id + refresh 注册） |
| 高风险点「确认下发」返回 409 | 事件已不在 `awaiting_confirm`（可能超时）；重开场景 B |
| `/api/health` 里 `llm_ok=false` | `.env` 未配或网关不可达；保持 `NO_LLM=true` 可正常演示 |
| 3D 黑屏 | 容器尺寸为 0 或 WebGL 被禁用；切 2D 平面，或换 Chrome 并开启硬件加速 |
| Docker 构建卡在拉镜像 502 | 配置 `registry-mirrors`（Docker Desktop → Settings → Docker Engine） |
| 页面能打开但所有数据加载失败（右上角「后端未连接 / Failed to fetch」） | 前端在跨源请求后端。0.6.0-day6 起前端默认同源相对路径，正常不会出现；若自行设了 `VITE_API_BASE=http://localhost:8000` 而页面在 `127.0.0.1`，即成为跨源请求，需把该 host 加入 `CASSIE_CORS_ORIGINS` 或去掉 `VITE_API_BASE` 重新构建 |
| 端口占用 | 改 `CASSIE_PORT` 或 compose 的 `ports` 映射 |
| 记忆库在容器里丢失 | 检查 `CASSIE_DB_PATH=/data/cassie_memory.db` 与 `cassie_data` 卷是否挂上 |

## 9. WorkSwarm 部署（应用插件 + 插件包 + 专家/专家团）

除独立部署（uvicorn / Docker）外，CASSIE 已按当前 WorkSwarm（2026-12 build，source_commit `018f234`）的**真实加载规则**装好四类资产：

### 9.1 安装位置（宿主实际读取的目录，本机已装）

| 资产 | 类型 | 安装位置 | 验证 |
|---|---|---|---|
| `cassie-demo-panel` | 应用插件（侧栏 iframe 面板） | `~/.jiuwenswarm/application_plugins/cassie-demo-panel/` | 宿主 SDK 验证：`register_extensions` 成功、`FrontendContribution(render_mode=iframe, entrypoint=index.html)`、3 个 WS 方法注册成功 |
| `cassie-emergency-toolkit` | 能力扩展包（7 个 Tool） | `~/.jiuwenswarm/agent/workspace/plugins/plugin_packages/local/cassie-emergency-toolkit/`（marketplace `installed=true`） | 宿主 `openjiuwen.harness.resources.load_plugin_package` 解析成功（tools=7） |
| `cassie-evacuation-expert` | 专家（agent_template） | `~/.jiuwenswarm/agent/workspace/plugins/agent_templates/local/cassie-evacuation-expert/` | 宿主 `import_agent_template` 成功 |
| `cassie-emergency-command-team` | 专家团（agent_group，19 角色） | `~/.jiuwenswarm/.agent_teams/agent_groups/local/cassie-emergency-command-team/` | 宿主 `import_agent_group` 成功 |

### 9.2 安装命令（宿主自己的 API，不是手工拷贝）

用 WorkSwarm 自带运行时（`JIUWENSWARM_EXECUTABLE`）执行：

```python
import jiuwenswarm.server.runtime.extension_package_manager as epm
epm.import_plugin_package({"path": r"<repo>\ecosystem\plugins\cassie-emergency-toolkit"})
epm.import_agent_template({"path": r"<repo>\ecosystem\experts\cassie-evacuation-expert"})
epm.import_agent_group({"path": r"<repo>\ecosystem\agent-groups\cassie-emergency-command-team"})
```

应用插件：把整个 `cassie-demo-panel/` 目录复制到 `~/.jiuwenswarm/application_plugins/`（宿主启动时扫描含 `extension.yaml` / `extension.py` 的子目录）。

> **兼容性备注**：应用插件 SDK 的导入入口是 `jiuwenswarm.extensions.sdk`（转发到 `agent_gateway.extensions.sdk`）；
> 不要写 `jiuwenswarm.extensions.sdk.application_plugin`（旧版子模块路径，本宿主没有，会 ImportError，宿主随后把插件目录
> 重命名为 `.disabled-*` 导致"不显示"）。`extension.py` 已做双路径 fallback。

### 9.3 使用

- **重启 WorkSwarm**（应用插件与插件/专家列表在启动时扫描）；
- 应用插件：侧栏「CASSIE 应急疏散决策台」→ 内嵌 `http://127.0.0.1:8000`（顶栏可改后端地址、探测健康；后端未启动时面板给启动指引）；
- 插件包：新对话输入区勾选「CASSIE 应急工具包」chip；
- 专家：智能体中心 →「我的专家」→ CASSIE 应急疏散专家；
- 专家团：专家 →「我的专家 → 专家团」→ CASSIE 应急疏散指挥团（19 角色）。

### 9.4 卸载

删除上表对应目录（应用插件另删 `~/.jiuwenswarm/cassie-demo-panel.json` 配置），重启 WorkSwarm。

### 9.5 自包含与分发包（可发给别人）

- **自包含**：Skill / 插件 / 专家团内嵌 `_core/`（算法内核）与 `data/venue_school.json`，运行脚本优先用内嵌 core；
  已用系统 Python（无本仓库 backend）独立验证，数值与 DEMO 全精度一致（A 0.65414 / B 0.81644）。
- **本机 Skill**：`~/.jiuwenswarm/agent/workspace/skills/cassie-evacuation-router/` 与 `.../cassie-emergency-swarm/`（重启/新会话可调用）。
- **分发包**：`python scripts/pack_assets.py` → `../_dist_assets/*.zip`（6 个，含 `INSTALL.md`；未发布 Hub）。
  对方安装：Skill 解压到 `skills/`；插件/专家/专家团用宿主 `extension_package_manager.import_*`；应用插件解压到
  `application_plugins/` 并先启动 CASSIE 后端；全部重启 WorkSwarm 生效。
