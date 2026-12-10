# C.A.S.S.I.E.（突发事件智能疏散中央自主决策服务系统）

> openJiuwen 智能体创新大赛 · 决赛 DEMO · 团队「四校联盟CASSIE」
> 仓库：https://github.com/112114141/C.A.S.S.I.E.

## 简介
C.A.S.S.I.E. 是多 Agent 协同的应急疏散中央决策中枢：实时感知 → 威胁评估 → 最优路线规划（含防踩踏分流 min-max）→ 风险分级（低风险自主执行 / 高风险主方案+2 备选+人工确认、决策权在人）→ 广播+推送 → DSM 记忆 → 自演进。

## 目录结构
- `backend/` FastAPI + openjiuwen（agent-core）+ SQLite
- `frontend/` Vite + React + TypeScript + Three.js（@react-three/fiber / drei）
- `docs/` 架构/技术方案/部署说明
- `ecosystem/` 生态资产（Skill / SwarmSkill / 生态报告）
- `demo/` 演示视频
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
3D 场景唯一数据源为 `floorplans/` 下每层平面图（1F.png / 2F.png …，支持 jpg/png/pdf）。
当前已按团队提供的《致远楼全楼层信息汇总》与 1F–4F 疏散示意图完成建模：**仅 1–4 层为详细建模，5–10 层沿用 4 层布置，11–12 层为简化占位**（UI 以 `*` 标注简化层）。仓库不提交真实平面图（隐私合规），仅提交派生的 `venue_school.json`。

1–4 层已逐图复核（OCR + 视觉核读“上/中/下带 + 西→东”顺序）：1F/2F/3F 为三条房间带（北排 / 中排 / 南排）+ 两条走廊，4F 为两条房间带；1F 北排为“第六阶梯教室 | 北门 | 第七阶梯教室”，3F 南排为“合四 | 合三 | 多媒体管理室”。房间宽深为按权重分配的拓扑近似（图纸无尺寸），不是施工图复刻，详见 `docs/decisions.md §8`、`docs/floorplan_extraction.md §7`。

前端提供两种疏散可视化：3D（整栋分层展开 / 单层聚焦，路线用管道、粗细=人数，出口柱颜色=利用率）与 2D 平面（虚线路线、房间底色、火点定位）。

## 测试
```bash
cd backend
.venv\Scripts\python.exe -m pytest -q      # Windows；Linux/macOS: python -m pytest -q
```
前端构建校验：`cd frontend && npm run build`。
接口联调：启动后访问 `http://127.0.0.1:8000/docs`，事件链路见 `docs/events_pipeline.md`。

## 状态
Day5 完成：前端事件链路 UI（场景 A/B 触发、AgentTrace 实时轨迹、高风险确认弹窗三方案对比、广播文案+语音播报、决策解释、历史参照、SMH 状态灯）+ 3D/2D 疏散可视化（路线、出口利用率热力、火点），后端单端口托管前端；本地 DeepSeek 兼容网关已接通（`deepseek-v4.1-flash-1017`）。1–4F 几何已按图复核重构（`docs/decisions.md §8`）。下一步：openjiuwen 真接入（ReActAgent/WorkflowAgent/JiuwenMemory）、`/api/drills`、Docker 镜像与必交文档。
