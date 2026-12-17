# C.A.S.S.I.E.（突发事件智能疏散中央自主决策服务系统）

> openJiuwen 智能体创新大赛 · 决赛 DEMO · 团队「四校联盟CASSIE」
> 仓库：https://github.com/112114141/C.A.S.S.I.E.

## 简介
C.A.S.S.I.E. 是多 Agent 协同的应急疏散中央决策中枢：实时感知 → 威胁评估 → 最优路线规划（含防踩踏分流 min-max）→ 风险分级（低风险自主执行 / 高风险主方案+2 备选+人工确认、决策权在人）→ 广播+推送 → DSM 记忆 → 自演进。

## 目录结构
- `backend/` FastAPI + openjiuwen（agent-core）+ SQLite
- `frontend/` Vite + React + TypeScript + Three.js（@react-three/fiber / drei）
- `docs/` 架构/技术方案/部署说明/运维手册（`operations.md`）
- `deploy/` 企业部署（compose.prod / nginx / systemd / env 模板）
- `scripts/` 工具（压测 `stress_test.py`、备份 `backup_db.py`、打包）
- `ecosystem/` 生态资产（Skill / SwarmSkill / 插件 / 专家 / 专家团 / 连接器 / 应用插件）
- `demo/` 演示视频与截图
- `presentation/` 答辩 PPT

## 运行（快速开始）

**演示 / 评委（单端口，推荐）**
```bash
cd frontend && npm install && npm run build   # 生成 frontend/dist
cd ../backend
python -m venv .venv && .venv\Scripts\activate   # Windows；Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                            # 不配 LLM 时保持 NO_LLM=true 即可运行
uvicorn app.main:app --port 8000
```
打开 http://127.0.0.1:8000/ 即为界面（同一端口同时提供 `/api/*` 与 `/docs`）。

**开发（前端热更新）**
```bash
cd frontend && npm run dev -- --port 5180
```

LLM（可选）：在 `backend/.env` 填 `API_BASE/API_KEY/MODEL_NAME` 并把 `NO_LLM=false`。若本机已有网关，可只改 `.env`；环境变量覆盖必须用 `CASSIE_` 前缀（避免宿主同名变量串号）。

## 平面图说明（floorplans）
3D/2D 场景的唯一数据源是 `backend/app/data/venue_school.json`（由 `backend/app/data/gen_venue_from_plans.py` 依据《致远楼全楼层信息汇总》与 1F–4F 疏散示意图生成）；`floorplans/` 下的平面图仅为建模参考，不入库。
当前已完成建模：**仅 1–4 层为详细建模（房间名/人数在图上标注），5–10 层沿用 4 层布置（房间号按层改号 205xx–210xx，房间名不标注），11–12 层为简化层**（UI 以 `*` 标注简化层）。仓库不提交真实平面图（隐私合规），仅提交派生的 `venue_school.json`。

1–4 层已逐图复核（OCR + 视觉核读"上/中/下带 + 西→东"顺序）：1F/2F/3F 为三条房间带（北排 / 中排 / 南排）+ 两条走廊，4F 为两条房间带；1F 北排为"第六阶梯教室 | 北门 | 第七阶梯教室"，2F 中排含"现代管理实验中心/机房"、南排含"合四 | 合三"，3F 南排为"合四 | 合三 | 多媒体管理室"。房间宽深为按权重分配的拓扑近似（图纸无尺寸），不是施工图复刻，详见 `docs/decisions.md §8/§12`、`docs/floorplan_extraction.md §7/§8`。

前端提供两种疏散可视化：3D（单层聚焦为近垂直俯视、文字横平竖直；分层展开两列各 6 层、每层挂楼层号标牌；路线用管道、粗细=人数，出口柱颜色=利用率；**触发场景自动跳到事发楼层**）与 2D 平面（上北下南、虚线路线、房间底色、火点定位；5F+ 不标房间名）。

## 测试
```bash
cd backend
.venv\Scripts\python.exe -m pytest -q      # Windows；Linux/macOS: python -m pytest -q
```
前端构建校验：`cd frontend && npm run build`。
接口联调：启动后访问 `http://127.0.0.1:8000/docs`，事件链路见 `docs/events_pipeline.md`。

## Docker 一键部署（推荐给评委）
```bash
docker compose up -d --build        # 首次约 3–10 分钟（拉镜像 + 装依赖）
# 打开 http://127.0.0.1:8000/
```
容器默认 `CASSIE_NO_LLM=true`，无模型也能完整演示（走 WorkflowAgent + 规则，数值不减）；
接真模型时在 shell 里导出 `CASSIE_NO_LLM=false CASSIE_API_BASE=... CASSIE_API_KEY=... CASSIE_MODEL_NAME=...` 再起。
前端以同源相对路径请求 `/api`，容器映射到任意端口（`8000:8000` 或自定义）都能直接用，无需改 CORS。
详见 `docs/deployment.md`。

## 运维（企业部署）
生产用 `deploy/docker-compose.prod.yml`（非 root、日志轮转、资源限制、健康检查）+ `deploy/nginx/cassie.conf`（TLS/HSTS/安全头，SSE 关闭缓冲）。
- 健康探针：`/api/healthz`（存活）、`/api/readyz`（就绪：venue+DB）
- 指标：`/metrics`（Prometheus 文本：请求量/延迟/引擎/降级/LLM）
- 可选鉴权：`CASSIE_API_TOKEN`（`/api/*` 需 X-API-Token；探针/指标豁免）
- 备份/恢复：`python scripts/backup_db.py --keep 14`（在线备份 + 完整性校验）
- 稳定性压测：`python scripts/stress_test.py --count 20 --interval 90`（30 分钟 ≥20 事件，输出 JSON 日志）
- 完整手册：`docs/operations.md`（配置项 / 升级回滚 / 监控告警 / 日志 / 安全 / 容量 / 排障 / 多建筑接入）

## 状态
**Day10.1（2026-12-17）**：30 分钟压测 20/20 通过（P95 3.1s）；新增排障 Skill `cassie-demo-playbook`；已向官方仓提交 issue #4005 / PR #4006；演示视频扩至 2:08（含演练自演进段）。

**Day10（2026-12-17）企业级运维**：健康探针 `/api/healthz` `/api/readyz` + Prometheus `/metrics` + 可选 Token 鉴权 + 结构化访问日志 + 请求体上限；`deploy/`（非 root prod compose / nginx TLS+SSE / systemd）、`scripts/backup_db.py`（在线备份+校验）、`scripts/stress_test.py`（≥20 事件压测）；3D 加俯视复位与点击房间详情；输入校验 400 加固。

**Day6 完成（v0.6.0-day6）**：openjiuwen 0.1.22 真接入 —— `ReActAgent` 自主编排 6 个算法工具（回调采集思考与工具出入参）、
`WorkflowAgent` 固定图 + 条件边、`ToolCard/LocalFunction` 9 张工具卡、`Runner` 资源管理；三级降级（ReAct → Workflow → 规则）
失败不污染轨迹、缺步补算如实标注；`POST /api/drills` 演练自演进（3 轮人流 + 复跑校验 + 无改善回滚）；
前端轨迹带生态组件徽章、事件卡片显示「引擎 react · 工具调用 6 · 模型调用 7」、决策面板新增演练对比卡片。

Day5：前端事件链路 UI（场景 A/B、AgentTrace 实时轨迹、高风险确认弹窗三方案对比、广播+语音、决策解释、历史参照、状态灯）
+ 3D/2D 疏散可视化；Day1–4：算法库（危险半径/Dijkstra/min-max 分流/风险分级）、12 层场所数据、SQLite 四层记忆、事件状态机与 SSE。

测试：`pytest` **52 passed, 1 skipped**（默认走确定性引擎，约 11s 可重复）；真机 LLM 链路
`CASSIE_LIVE_LLM=1 pytest tests/test_react_live.py`（约 78s）。
已知限制与后续规划见 `docs/technical_solution.md §9`；可视化观感仍在打磨（已列入 backlog）。
