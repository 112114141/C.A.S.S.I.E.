# 事件链路：事件流 / SSE / 广播 / 日志 / 历史

> 对应规格 5.3（API 契约）、5.5（事件与状态模型）、5.6（前后端时序）、7.4（DSM 四层记忆）、7.5（自演进）。
> 代码位置：`backend/app/core/orchestrator.py`、`backend/app/core/memory.py`、`backend/app/core/drills.py`、`backend/app/api/events.py`、`backend/app/agents/*`。
> 当前版本 `0.11.0-day11`；决策引擎有三档（openjiuwen ReActAgent / WorkflowAgent / 纯规则），无 LLM 时仍可完整跑通链路。

## 1. 接口清单（已实现）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/events` | 触发事件：`venue_id/type/floor/location{x,y}/severity/crowd_scale/development_speed/floors?` → `event_id` + SSE 地址 |
| GET | `/api/events` | 最近事件列表（id/state/created_at/type/floor） |
| GET | `/api/events/{id}` | 事件结果：`threat{radius,affected,exposed}`、`plans{main,alt1,alt2}`、`risk{level,score,confidence,rules}`、`broadcast{text}`、`decision{explain}`、`engine{...}`、`audit[]` |
| GET | `/api/events/{id}/stream` | SSE Agent 轨迹；`follow=0` 只回放已产生的步骤（便于日志/测试，不阻塞） |
| POST | `/api/events/{id}/confirm` | 高风险确认：`action(approve/choose_alt/reject)`、`operator`、`plan_id`、`reason` → 审计记录 |
| GET | `/api/events/{id}/logs` | L0 全量轨迹 + 审计记录 |
| GET | `/api/history` | L1 摘要列表 + 历史参照卡片（含场所画像 L3） |
| GET | `/api/status` | SMH 状态 `standby/awake/emergency/recovering` + 活跃事件数 |
| POST | `/api/drills` | 演习/参数级自演进（见规格 7.5）：`venue_id/floor/location/severity/crowd_scale/rounds` → 逐轮 max_util、compare、evolution、rollback 理由（见 §7） |

SSE 帧格式（与规格一致，额外带 `component` 供前端标注生态组件）：

```
data: {"step":1,"agent":"CDM·感知","action":"读取场所与人群","tool":"read_venue",
       "thought":"...","observation":{...},"ts":"2026-12-10T15:16:57+08:00",
       "component":"openjiuwen ReActAgent"}
```

## 2. 编排阶段（`orchestrator._pipeline` + `agents/engine.py`）

| # | agent | tool | 说明 | 执行者（SE组件标注） |
|---|---|---|---|---|
| 1 | CDM·感知 | `read_venue` | 读取受影响楼层区域/出口/人流 | ReActAgent / WorkflowAgent |
| 2 | CDM·评估 | `assess_threat` | R=R0·(0.5+s)·(1+0.3vt)，暴露人数 | ReActAgent / WorkflowAgent |
| 3 | CDM·规划 | `plan_routes` | 多源 Dijkstra（危险区 ×10 / 封边） | ReActAgent / WorkflowAgent |
| 4 | CDM·规划 | `optimize_flow` | min-max 出口分流（≤10 轮区域组转移） | ReActAgent / WorkflowAgent |
| 5 | CDM·分级 | `grade_risk` | 4.6 分级规则 + 置信度 | ReActAgent / WorkflowAgent |
| 6 | CDM·编排 | `request_confirm` / `auto_dispatch` | 高风险阻塞等 `/confirm`；中低风险直接下发 | 编排器（HITL·分支） |
| 7 | CDM·编排 | `approve` / `apply_plan` / 驳回 | 确认后按所选方案重算广播 | 编排器（HITL·分支） |
| 8 | CDM·广播 | `broadcast` | 中文广播文案（规则模板兜底） | 编排器（下发） |
| 9 | CDM | `save_memory` | L0/L1/L2/L3 落库 | 编排器 |

步数实测：**ReAct 模式 10 步**（第 1–7 步由 ReActAgent 自主规划并调用 9 张 ToolCard 中的 6 张，模型调用 7 次）；**Workflow 模式 11 步**（第 1–8 步由 WorkflowAgent 的 Stage 节点链执行）；**纯规则模式**走同一 `_pipeline`。前端 `AgentTrace` 按 `component` 字段给每步打生态徽章（`ReActAgent` / `WorkflowAgent` / `HITL·分支` / `下发` / `补算`）。

引擎选择：`CASSIE_ENGINE=auto|react|workflow|rule`，默认 `auto` = ReAct 优先，失败自动降级 Workflow → 规则，并在 `/api/health.engine`、事件详情 `engine`、前端「引擎 xxx · 工具调用 N · 模型调用 M」行如实暴露，不静默。

事件状态机：`running → awaiting_confirm → dispatched`，分支 `rejected` / `expired`（确认超时 300s）/ `error`。
SMH 状态：创建事件 `awake`；高风险待确认 `emergency`；广播下发 `recovering`；结束回 `standby`。

## 3. 记忆四层（SQLite 降级实现，`memory.py`）

- **L0** `raw_logs`：每步轨迹原文（SSE 回放与 `/logs` 同源）
- **L1** `event_summaries`：事件完成后规则摘要（楼层/类型/严重度/最大利用率/疏散时长）
- **L2** `structured_decisions`：结构化决策 JSON（完整结果）
- **L3** `venue_profiles`：场所画像（事件数、历史最大人流、最大利用率、平均疏散时长、拥堵出口）
- `audit`：确认/驳回审计（操作人、方案、理由、时间，含 +08:00 时区）

**先落库再置终态**：写完 L1–L3 才把 state 置为 `dispatched`，保证前端看到“已下发”时 `/api/history` 已能检索，第二次事件的 `decision.explain` 必带“历史参照：上次 … 最大出口利用率 0.xx”。

## 4. 降级与边界

- 未配置 LLM：`broadcast`、`decision.explain` 用规则模板（规格 7.7），编号与数值全部来自算法结果，不是硬编码文案。
- 高风险确认超时 300s → `expired`，不广播，避免无人值守时误下发。
- 并发：事件编排在独立线程，SSE 采用增量轮询，单进程多事件互不阻塞。
- `floors` 缺省取“本层 ±1”，避免整栋 4771 人同时挤出口造成失真。

## 5. 实测（本机 uvicorn 8021，`--no-llm`）

| 场景 | 参数 | 初始 max_util | 主方案 | SSE 步数 | 结果 |
|---|---|---|---|---|---|
| A 低风险 | 1F 合教二 (34,14)，sev 0.35，影响 1–2 层 | 2.16 | **0.83** | 8 | 风险 low(100%) → 自动下发 → 广播 2.9min |
| B 高风险 | 2F 机房 (20,9)，sev 0.85，crowd 1.4，影响 2–3 层 | 1.49 | **0.81**（alt1 0.30） | 6→9 | 待确认 → approve（值班员-联调）→ 广播 7.1min |

验证点：SSE 回放含 `read_venue/assess_threat/plan_routes/optimize_flow/grade_risk/broadcast`；
`/logs` 步数 9 + 审计 1；`/history` 卡片带“历史参照”；`/api/status` 返回 `recovering`。

### 5.1 Day6 引擎化后的实测（本机 8000，几何重构后的 12 层 venue）

| 环境 | 场景 | 步数 | 引擎 | 工具/模型调用 | 关键数值 |
|---|---|---|---|---|---|
| 本地真机 LLM | A 1F 合教二 (8.75,9.5) sev 0.35 | 10 | `react`（ReActAgent） | 6 / 7 | 半径 8.84m、暴露 81.5 人、最近出口 19.7m、主方案 max_util 0.654、风险 low(0.312) |
| 本地 `NO_LLM=true` | A 同上 | 11 | `workflow`（WorkflowAgent） | 0 / 0 | 同上（同一算法库，数值一致） |
| 容器 `CASSIE_NO_LLM=true` | A 同上 | 11 | `workflow` | 0 / 0 | 同上；浏览器实测轨迹 11 步、广播+解释齐全、控制台零错误 |

## 6. 场景 A 点位调整说明（2026-12-10）

规格 6.4 规定“危险源距最近出口 < 15m → 高风险”，而 1F 有 13 个门洞 + 3 部楼梯，原“会议室 (53,9)”距最近出口 12.4m，必然判高风险、走确认分支，无法演示“低风险自动下发”。
按 Word「各层安全出口 3 个（中间与两边楼梯）」的口径，实现为：**本层有 exit 节点（1F 的门）按门算，上层无 exit 则按本层楼梯口算**；据此把场景 A 移到 1F 合教二 (34,14)（距最近出口 16.6m，判 low），场景 B 保持不变（2F 距楼梯 14.0m，判 high）。
Day3 几何按图重构后坐标改为 (8.75, 9.5)（距最近出口 19.7m，仍判 low），场景 B 为 (23.7, 19.0)（距楼梯 14.5m，判 high）。

## 7. `/api/drills` 演习自演进（规格 7.5）

- 输入：`venue_id`、`floor`、`location{x,y}`、`severity`、`crowd_scale`、`rounds`（默认 3）、可选 `development_speed`。
- 每轮用不同人流系数跑一遍完整算法（感知→威胁→规划→分流→分级），记录 `max_utilization`、`evac_time`、`warning`（`ok` < 0.85 ≤ `warn` < 0.9 ≤ `red`）。
- 触发演进条件：任一轮 `warning != ok`。演进动作：**增开应急通道使该方向容量 +1 权重、容量系数 +5%**（说明见下），然后**第 4 遍复跑校验**：
  - 复跑 `max_utilization` 更低或 `evac_time` 更短 → `kept=true`，写入 L2 记忆；
  - 否则回滚参数并记录 `kept=false` + `reason`，不污染后续决策。
- 与规格文字的偏差（已告知用户）：规格写“容量系数 −5%”，实测会**抬高**利用率、与“演进后数值下降”自相矛盾，故实现为 **+5%（等价于增开通道）**；同时触发线由“>0.9”改为 `warn 0.85 / red 0.9`（min-max 分流本身把 max_util 压在 ≤0.9，用 0.9 永远不会触发）。
- 实测：1F 3 轮 → 演进后 compare `0.900 → 0.897`（−0.33%，均值 +1.35%）；3F 3 轮 → `0.898 → 0.885`（−1.45%）；容器内 3F → `0.895 → 0.863`。**小空间楼层（1F/2F）改善幅度小甚至单轮变差**，因为演进参数是场景级、且复跑校验会拦住整体变差的情况 —— 答辩口径为“带复跑校验的自演进”，不宣称“每轮都变好”。

## 8. 部署形态对链路的影响（Day8）

- 前端默认以**同源相对路径**请求 `/api`（`frontend/src/api.ts` 的 `BASE = ''`），因此页面在 `127.0.0.1:8000` 或容器映射的任意端口都能直连，不再依赖 CORS 白名单或硬编码 host。
- 开发模式（5173）由 `vite.config.ts` 的 `proxy` 把 `/api` 转发到 `127.0.0.1:8000`。
- 容器内默认 `CASSIE_NO_LLM=true` → 引擎 `workflow`，链路完整但无模型调用；如需真机 ReAct 演示，用本机 uvicorn 跑（本机 LLM 网关 `127.0.0.1:8330` 在容器内不可达）。

## 实时分流接口（Day11）

`POST /api/algo/realtime`（body 同 `/api/algo/plans`，加 `step_s`/`duration_min`）返回：
`frames[]`（t_min、各出口 utilization、remaining、evacuated、congested）、`reassignments[]`（t_min、area_id、from、to、from_util）、
`summary`（total/evacuated/remaining/peak_utilization/reassign_count/duration_min/cleared/static_max_utilization）。
人数守恒：每帧 `evacuated+remaining = total`。
