# cassie-emergency-swarm

> 多 Agent 应急疏散协作流程（SwarmSkill）：一个 **Leader（CDM 中央决策）** 带 4 个 **Worker（感知 / 评估 / 规划 / 广播）**，
> 把「一次突发事件 → 分级 → 分流方案 → 人工确认 → 多通道广播」这条链路固化为可复用的团队协作协议。
> 对应主仓 C.A.S.S.I.E. DEMO 的实际运行（`ReActAgent` 自主编排 + `WorkflowAgent` 确定性编排 + 高风险 HITL）。

## 1. 角色与分工

| 角色 | 职责 | 对应主仓实现 | 交接物 |
| --- | --- | --- | --- |
| **Leader（CDM）** | 决定“下一步调谁/调什么”，汇总风险与方案，产出决策摘要；不越权下发 | `ReActAgent`（`agents/cdm.py`）+ system prompt | 决策摘要、分支决策（auto / confirm） |
| Worker·感知 | 读场所：楼层、区域数、在楼人数、出口容量 | `tools.py::read_venue` → `pipeline.step_perception` | 感知观察（people/exits） |
| Worker·评估 | 危险半径、受影响节点、暴露人群 | `assess_threat` → `threat_model.compute_threat` | 威胁信息（radius/exposed） |
| Worker·规划 | 多源 Dijkstra 路径 + min-max 出口分流三方案 | `plan_routes`+`optimize_flow` → `graph`/`split_flow` | 三套方案（main/alt1/alt2） |
| Worker·广播 | 按选定方案生成中文广播 + 决策解释 | `draft_broadcast` → `pipeline.broadcast_text` | 广播文案（广播/短信/App） |
| **Human（值班员）** | 高风险时审批：确认 / 驳回 / 选备选 | 前端 `ConfirmDialog` + `POST /api/events/{id}/confirm` | 审批结论 + 审计记录 |

## 2. 协作流程（高层）

```
Leader 收到事件
  → 感知 → 评估 → 规划（Worker 依次返回，Leader 决定顺序）
  → 分级：low/medium → 自动广播；high → 挂起等待 Human 确认（HITL）
  → Human 确认后 → 广播 Worker 出文案 → 多通道下发 → 记忆落库
```

- **自主编排 vs 确定性编排**：正常走 Leader 自主选工具（ReActAgent）；LLM 不可用/超时自动降级为固定流程图（WorkflowAgent）；再不行走纯规则。三档共用同一套算法，**换编排不换数值**。
- **失败与交接**：任一 Worker 失败，Leader 不伪造“已完成”，缺步如实补算并标注；整段失败丢弃脏轨迹再降级。

## 3. HITL 确认点（关键）

- 触发：风险等级 = **high**（`risk_rules.evaluate_risk`）。
- 交互：向 Human 同时给出三套方案的「最大出口利用率 / 预计疏散时长」对比；Human 可选 **确认下发 / 驳回 / 采用备选(alt1|alt2)**。
- 超时：默认 300s 未确认 → 事件 `expired`，**不广播**（宁可停，不误发）。
- 审计：确认人、理由、实际采用方案写入 `audit` 表。
- 官方能力映射：openJiuwen 提供 `ConfirmInterruptRail` / `AskUserRail`（Rail 拦截式 HITL）；本流程的“多方案选择”用自研 `ConfirmDialog`（官方 `ConfirmPayload` 只有 approved/feedback，表达不了多方案），边界见主仓 `docs/decisions.md §1 微调2、§11`。

## 4. 输入 / 输出

- **输入**：`{venue_id, type, floor, x, y, severity, crowd_scale, development_speed, floors[]}`
- **输出**：`{threat, plans{main,alt1,alt2}, risk{level,score,confidence}, dispatch{action,plan_id,operator}, broadcast_text, memory}`

## 5. 适用场景与复用价值

- 校园/商场/地铁/场馆的高层或大空间**应急疏散指挥**；
- 任何“**先评估风险 → 出多方案 → 高风险需人拍板 → 多通道通知**”的决策型多 Agent 场景（应急、调度、风控）；
- 角色与交接协议与具体业务解耦，替换 Worker 的算法即可迁移到别的指挥类任务。

## 6. 关联文件

- `workflow.md`：阶段定义、每阶段输入输出、失败重试策略、HITL 节点。
- `example_run.md`：一次高风险事件的完整轨迹样例（与主仓 DEMO 日志一一对应）。
- 算法 Skill：`../skills/cassie-evacuation-router`（纯算法 CLI，可单独跑）。
