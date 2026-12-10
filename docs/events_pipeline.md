# Day4 事件链路：事件流 / SSE / 广播 / 日志 / 历史

> 对应规格 5.3（API 契约）、5.5（事件与状态模型）、5.6（前后端时序）、7.4（DSM 四层记忆）。
> 代码位置：`backend/app/core/orchestrator.py`、`backend/app/core/memory.py`、`backend/app/api/events.py`。
> 当前版本 `0.4.0-day4`；LLM 未配置时走规则模板（`--no-llm` 降级），链路不依赖模型。

## 1. 接口清单（已实现）

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/events` | 触发事件：`venue_id/type/floor/location{x,y}/severity/crowd_scale/development_speed/floors?` → `event_id` + SSE 地址 |
| GET | `/api/events` | 最近事件列表（id/state/created_at/type/floor） |
| GET | `/api/events/{id}` | 事件结果：`threat{radius,affected,exposed}`、`plans{main,alt1,alt2}`、`risk{level,score,confidence,rules}`、`broadcast{text}`、`decision{explain}`、`audit[]` |
| GET | `/api/events/{id}/stream` | SSE Agent 轨迹；`follow=0` 只回放已产生的步骤（便于日志/测试，不阻塞） |
| POST | `/api/events/{id}/confirm` | 高风险确认：`action(approve/choose_alt/reject)`、`operator`、`plan_id`、`reason` → 审计记录 |
| GET | `/api/events/{id}/logs` | L0 全量轨迹 + 审计记录 |
| GET | `/api/history` | L1 摘要列表 + 历史参照卡片（含场所画像 L3） |
| GET | `/api/status` | SMH 状态 `standby/awake/emergency/recovering` + 活跃事件数 |
| POST | `/api/drills` | 演习/参数级自演进 —— **Day5 实现**（见规格 7.5） |

SSE 帧格式（与规格一致，额外带 `component` 供前端标注生态组件）：

```
data: {"step":1,"agent":"CDM·感知","action":"读取场所与人群","tool":"read_venue",
       "thought":"...","observation":{...},"ts":"2026-12-10T15:16:57+08:00",
       "component":"openjiuwen ReActAgent"}
```

## 2. 编排阶段（`orchestrator._pipeline`）

| # | agent | tool | 说明 |
|---|---|---|---|
| 1 | CDM·感知 | `read_venue` | 读取受影响楼层区域/出口/人流 |
| 2 | CDM·评估 | `assess_threat` | R=R0·(0.5+s)·(1+0.3vt)，暴露人数 |
| 3 | CDM·规划 | `plan_routes` | 多源 Dijkstra（危险区 ×10 / 封边） |
| 4 | CDM·规划 | `optimize_flow` | min-max 出口分流（≤10 轮区域组转移） |
| 5 | CDM·分级 | `grade_risk` | 4.6 分级规则 + 置信度 |
| 6 | CDM·编排 | `request_confirm` / `auto_dispatch` | 高风险阻塞等 `/confirm`；中低风险直接下发 |
| 7 | CDM·编排 | `approve` / `apply_plan` / 驳回 | 确认后按所选方案重算广播 |
| 8 | CDM·广播 | `broadcast` | 中文广播文案（规则模板兜底） |
| 9 | CDM | `save_memory` | L0/L1/L2/L3 落库 |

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
- `floors` 缺省取“本层 ±1”，避免整栋 4603 人同时挤出口造成失真。

## 5. 实测（本机 uvicorn 8021，`--no-llm`）

| 场景 | 参数 | 初始 max_util | 主方案 | SSE 步数 | 结果 |
|---|---|---|---|---|---|
| A 低风险 | 1F 合教二 (34,14)，sev 0.35，影响 1–2 层 | 2.16 | **0.83** | 8 | 风险 low(100%) → 自动下发 → 广播 2.9min |
| B 高风险 | 2F 机房 (20,9)，sev 0.85，crowd 1.4，影响 2–3 层 | 1.49 | **0.81**（alt1 0.30） | 6→9 | 待确认 → approve（值班员-联调）→ 广播 7.1min |

验证点：SSE 回放含 `read_venue/assess_threat/plan_routes/optimize_flow/grade_risk/broadcast`；
`/logs` 步数 9 + 审计 1；`/history` 卡片带“历史参照”；`/api/status` 返回 `recovering`。

## 6. 场景 A 点位调整说明（2026-12-10）

规格 6.4 规定“危险源距最近出口 < 15m → 高风险”，而 1F 有 13 个门洞 + 3 部楼梯，原“会议室 (53,9)”距最近出口 12.4m，必然判高风险、走确认分支，无法演示“低风险自动下发”。
按 Word「各层安全出口 3 个（中间与两边楼梯）」的口径，实现为：**本层有 exit 节点（1F 的门）按门算，上层无 exit 则按本层楼梯口算**；据此把场景 A 移到 1F 合教二 (34,14)（距最近出口 16.6m，判 low），场景 B 保持不变（2F 距楼梯 14.0m，判 high）。