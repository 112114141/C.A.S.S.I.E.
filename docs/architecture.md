# 系统架构设计

> C.A.S.S.I.E.（Campus Autonomous Safety & Siting Intelligence Engine）— 应急管理大学致远楼疏散中央自主决策 DEMO。
> 团队：四校联盟CASSIE ｜ 版本：0.11.0-day11 ｜ 更新：2026-12-11

## 1. 设计目标

1. **把「决策」做成可看的过程**：不是给一个疏散结论，而是把感知→威胁评估→路径规划→分流→分级→确认→广播的每一步、
   每个工具的出入参、模型的思考都推到前端，让评委能核验数值从哪来。
2. **AI 编排与确定性算法分离**：数值由可复算的算法库给出，openjiuwen 的 Agent 负责「决定按什么顺序、用什么工具」；
   模型不可用时不减数值、不崩流程（三级降级）。
3. **演示环境零依赖可跑**：默认 `CASSIE_NO_LLM=true` 用确定性引擎，评委机器无需任何大模型服务；
   本机演示时接 OpenAI 兼容网关，同一套接口与 UI，只换引擎。
4. **工程可交付**：单容器部署、SQLite 四层记忆、审计表、34 条自动化测试。

## 2. 总体架构

### 2.1 架构图

```
┌──────────────────────── 浏览器（React 19 + three.js）────────────────────────┐
│ 场景 A/B 触发 │ 3D 沙盘/3D 分层/2D 图纸 │ Agent 轨迹(组件徽章) │ 确认弹窗 │ 广播+语音 │ 演练自演进 │
└──────────────┬───────────────────────────────────────────────────────────────┘
               │ REST（/api/events·/api/drills·/api/history）+ SSE（/api/events/{id}/stream）
┌──────────────▼──────────────── FastAPI（backend/app）────────────────────────┐
│ api/  events.py（建事件·SSE·确认·日志）  drills.py（自演进）  routes.py（场所/示例/健康）│
├─────────────────────────────────────────────────────────────────────────────┤
│ core/orchestrator.py  事件状态机 + 线程 + 广播/解释 + 人工确认等待（HITL）      │
│ core/pipeline.py      DecisionRun：入参归一化 + 五步算法结果缓存 + 文案生成    │
│ core/{threat_model,graph,split_flow,risk_rules}.py  可复算的疏散算法库         │
│ core/{venue,memory,drills}.py  场所装载 / SQLite 四层记忆 / 演练自演进         │
├─────────────────────────────────────────────────────────────────────────────┤
│ agents/  engine.py（三级引擎门面 + buffer 提交）                               │
│          cdm.py（ReActAgent + rail 回调）  flow.py（Workflow/WorkflowAgent）    │
│          tools.py（9 张 ToolCard）  trace.py（回调→轨迹）  runtime.py（事件循环）│
└──────────────┬──────────────────────────────────────────────────────────────┘
               │ openjiuwen 0.1.22（Runner / ReActAgent / Workflow / WorkflowAgent / ToolCard）
┌──────────────▼──────────────────────────────────────────────────────────────┐
│ SQLite：L0 raw_logs / L1 event_summaries / L2 structured_decisions / L3 venue_profiles + audit │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 分层说明

| 层 | 职责 | 关键文件 |
| --- | --- | --- |
| 交互层 | 场景触发、三种视图、轨迹滚动、确认与方案切换、演练对比 | `frontend/src/{App,AgentTrace,ConfirmDialog,Building3D,FloorPlan2D,DrillPanel}.tsx` |
| 接口层 | 事件生命周期、SSE 帧、确认、历史、健康/引擎状态、演练 | `backend/app/api/{events,drills,routes}.py` |
| 编排层 | 状态机（running→awaiting_confirm→dispatched/…）、HITL 阻塞等待、广播与解释 | `backend/app/core/orchestrator.py` |
| 引擎层 | ReActAgent → WorkflowAgent → 规则 三级降级；失败轨迹丢弃；缺步补算 | `backend/app/agents/*` |
| 算法层 | 危险半径、Dijkstra 路径、min-max 分流、风险分级 | `backend/app/core/{threat_model,graph,split_flow,risk_rules,pipeline}.py` |
| 记忆层 | L0–L3 四层 + 审计，`/api/history` 历史参照 | `backend/app/core/memory.py` |

## 3. 多 Agent 协作流程

### 3.1 Agent 分工

| 角色 | 类型 | 职责 |
| --- | --- | --- |
| CASSIE-CDM | `ReActAgent`（真 LLM） | 主决策大脑：读场所→评威胁→算路线→做分流→定风险→起草广播，自行决定调用顺序，每步先写一句目的 |
| CASSIE 流程 | `WorkflowAgent` | 确定性备份：固定图 start→perception→threat→routing→flow→grading→branch→(auto/confirm)→broadcast→end |
| 编排器 | 普通线程（非 Agent） | 事件状态机、SSE 广播、高风险时挂起等待人工确认（超时 300s → expired） |
| 记忆 | SQLite 四层 | L0 轨迹 / L1 摘要 / L2 决策 / L3 场所画像 + 审计 |

> 规格书里的 19 Agent 蓝图是设计愿景；**当前落地的是核心子集**（上表 3 个运行时角色），
> 其余角色（结构 Agent、人群 Agent、通信 Agent 等）以算法库 + 文档形式体现，见 `docs/technical_solution.md` §9。

### 3.2 一次事件的实际协作时序

```
POST /api/events
  → orchestrator 起线程 → engine.run_decision
      ├─ ReActAgent（有 LLM）：模型逐轮选工具 → 工具算算法 → 回调产出轨迹（component=openjiuwen ReActAgent）
      ├─ 模型少调的工具：编排层补算（action 标「（补算）」）
      └─ 失败：整段 buffer 丢弃 → WorkflowAgent → 规则
  → 风险 high：orchestrator 推送 awaiting_confirm（component=CASSIE orchestrator（HITL 分支））
      └─ 前端弹窗三方案对比 → 值班员确认/驳回/选备选 → 超时 expired
  → 生成广播（component=openjiuwen WorkflowAgent 或 orchestrator（下发））
  → 先落库再置 dispatched → SSE 终帧 action=done
```

## 4. 上下文与记忆

- **单事件上下文**：`DecisionRun` 持有入参、五步结果缓存与「已算步骤」标记，工具被重复调用时直接返回缓存。
- **跨事件记忆**：

| 层 | 表 | 用途 |
| --- | --- | --- |
| L0 | `raw_logs` | 每条轨迹原始记录（`/api/events/{id}/logs`） |
| L1 | `event_summaries` | 事件摘要（`/api/history` 历史参照） |
| L2 | `structured_decisions` | 完整决策 JSON（可复盘） |
| L3 | `venue_profiles` | 场所画像：历史最大人流 / 最大利用率 / 平均疏散时长 / 拥堵出口 |
| 审计 | `audit` | 人工确认、驳回、备选方案的操作人与理由 |

- **一致性约束**：先写库再置终态，保证前端看到 `dispatched` 时 `/api/history` 已可检索。
- 官方 `JiuwenMemory` 未接入，替换点写在 `core/memory.py:8` 的注释处（理由见 `ecosystem/ecosystem_report.md` §1.3）。

## 5. 多模态设计

| 模态 | 实现 | 说明 |
| --- | --- | --- |
| 3D 楼层 | three.js + @react-three/fiber（正交相机、浅色沙盘） | 单层聚焦 / 分层展开两种取景；房间标签用 canvas 纹理 sprite（不用 drei `Html`，避免 removeChild 崩溃） |
| 2D 平面 | 原生 SVG（`FloorPlan2D.tsx`） | 按图纸坐标绘制，**上北下南**与原疏散图同向；出口利用率百分比标在楼外 |
| 轨迹 | SSE + `AgentTrace` | 每步含思考/工具/观察/时间，标题行带生态组件徽章 |
| 语音 | 浏览器 `speechSynthesis` | 广播文案可重播（演示机需有中文语音包） |
| 数据 | JSON（`backend/app/data/venue_school.json`） | 12 层 / 500 节点 / 527 边 / 204 区域 / 4771 人 |

## 6. 接口设计

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| POST | `/api/events` | 建事件（venue 404 / 灾种·楼层·坐标 400 校验） |
| GET | `/api/events/{id}` | 事件详情（含 threat/plans/risk/broadcast/decision/engine/audit） |
| GET | `/api/events/{id}/stream?follow=1` | SSE 轨迹（帧：step/agent/action/tool/thought/observation/ts/component） |
| GET | `/api/events/{id}/logs` | L0 轨迹 + 审计 |
| POST | `/api/events/{id}/confirm` | 确认 / 驳回 / 采用备选（plan_id） |
| GET | `/api/history` | 历史参照（L1 摘要） |
| GET | `/api/status` | 编排器状态灯（standby/awake/emergency/recovering） |
| POST | `/api/drills` | 自演进演练（3 轮 + 复跑校验） |
| GET | `/api/health` | 版本 / openjiuwen / LLM / 引擎 / agents / tools |
| GET | `/api/engine` | 引擎设置与上次实际执行情况 |

## 7. 项目结构

```
cassie-demo/
├─ backend/
│  ├─ app/{main,config}.py
│  ├─ app/api/{events,drills,routes}.py
│  ├─ app/agents/{engine,cdm,flow,tools,trace,runtime}.py
│  ├─ app/core/{orchestrator,pipeline,threat_model,graph,split_flow,risk_rules,venue,memory,drills}.py
│  ├─ app/data/{venue_school.json,gen_venue_from_plans.py}
│  ├─ tests/（57 passed，conftest 强制确定性引擎）
│  ├─ Dockerfile   requirements.txt
├─ frontend/src/{App,AgentTrace,ConfirmDialog,Building3D,FloorPlan2D,DrillPanel,SceneBoundary,geometry,api}.tsx
├─ docs/（架构/技术/部署/事件链路/图纸提取/决策记录/参考资料）
├─ ecosystem/（生态使用与贡献、issue 草案）
├─ demo/  presentation/（视频与 PPT 素材）
└─ docker-compose.yml
```

## 8. openJiuwen 框架的使用位置

| 组件 | 位置 | 作用 |
| --- | --- | --- |
| `ReActAgent` / `AgentCard` / `ReActAgentConfig` | `agents/cdm.py:48` | 主决策智能体（max_iterations=8，串行工具调用） |
| `AgentCallbackEvent.AFTER_MODEL_CALL/AFTER_TOOL_CALL` | `agents/cdm.py:87` | 采集思考与工具出入参 → 轨迹 |
| `ToolCard` / `LocalFunction` | `agents/tools.py:88` | 10 张工具卡（7 算法 + 3 分支骨架） |
| `Workflow` / `WorkflowCard` / `Start` / `End` / `WorkflowComponent` | `agents/flow.py:34` | 确定性编排图（含条件边） |
| `WorkflowAgent` | `agents/flow.py:143` | 托管执行固定流程；失败回退 `Runner.run_workflow` |
| `Runner.run_agent` / `resource_mgr` | `agents/cdm.py:58`、`flow.py:144` | 执行与资源注册（`refresh=True` + 唯一 id + 跑完释放） |
| `ConfirmInterruptRail` / `AskUserRail`（官方 HITL） | `tests/test_confirm_rail.py` | 敏感工具执行前确认；已验证可注册到 core `ReActAgent`，运行时高风险用自研 `ConfirmDialog`（多方案选择） |

详细的行号级调用链与效果数据见 `ecosystem/ecosystem_report.md`。