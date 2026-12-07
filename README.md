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
图纸到位前，`backend/app/data/venue_school.json` 为**简化占位**（`simplified=true`），3D 场景数据驱动读取；图纸到位后按交接书 5.4.1 管道重新解析替换。仓库不提交真实平面图（隐私合规），仅提交派生的 venue JSON。

## 状态
Day1 进行中：骨架 + 场景占位 + 3D 依赖就绪。后续按 Day2–Day8 推进（详见 docs/decisions.md 与每日进度报告）。
