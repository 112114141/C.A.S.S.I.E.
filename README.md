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
后端：
```bash
cd backend
python -m venv .venv && .venv\Scripts\activate   # Windows
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --reload --port 8000
```
前端：
```bash
cd frontend
npm install
npm run dev
```

## 平面图说明（floorplans）
3D 场景唯一数据源为 `floorplans/` 下每层平面图（1F.png / 2F.png …，支持 jpg/png/pdf）。
当前已按团队提供的《致远楼全楼层信息汇总》与 1F–4F 疏散示意图完成建模：**仅 1–4 层为详细建模，5–10 层沿用 4 层布置，11–12 层为简化占位**（UI 以 `*` 标注简化层）。仓库不提交真实平面图（隐私合规），仅提交派生的 `venue_school.json`。

## 测试
```bash
cd backend
.venv\Scripts\python.exe -m pytest -q      # Windows；Linux/macOS: python -m pytest -q
```
前端构建校验：`cd frontend && npm run build`。
接口联调：启动后访问 `http://127.0.0.1:8000/docs`，事件链路见 `docs/events_pipeline.md`。

## 状态
Day4 完成：事件链路（`/api/events` + SSE + 确认 + 广播 + 日志/历史/状态）与 DSM 四层记忆已跑通；下一步前端 AgentTrace/确认弹窗与 3D 路线、分流可视化（详见 docs/decisions.md、docs/events_pipeline.md）。
