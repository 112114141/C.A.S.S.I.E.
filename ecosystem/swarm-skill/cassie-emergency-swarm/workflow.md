# cassie-emergency-swarm · 工作流定义

> 阶段定义、输入输出、失败重试与 HITL 节点。可直接映射到主仓 `backend/app/agents/flow.py` 的
> `Workflow`（Start → perception → threat → routing → flow → grading → branch → auto/confirm → broadcast → End），
> 以及 `core/orchestrator.py` 的事件状态机。

## 阶段总览

| # | 阶段 | 执行者 | 输入 | 输出 | 失败策略 |
| --- | --- | --- | --- | --- | --- |
| 1 | 感知 perception | Worker·感知 | event | 楼层/区域数/在楼人数/出口容量 | 失败 → 降级固定流程重试一次 → 再失败走规则 |
| 2 | 威胁 assessment | Worker·评估 | event + venue | 危险半径 R / 受影响节点 / 暴露人数 | 同上 |
| 3 | 路径 routing | Worker·规划 | venue + hazard | 各区到出口的多源最短路（Dijkstra） | 无可达路径 → 标记 blocked 并如实上报 |
| 4 | 分流 optimization | Worker·规划 | 路径 + 出口容量 | main/alt1/alt2 三方案 + 最大利用率 | 无改善 → 保留初始分配并记录原因 |
| 5 | 分级 grading | Leader（算法） | 严重度/密度/暴露比/距出口 | risk.level（low/medium/high）+ 置信度 | 数据缺失 → 降置信度，不伪造 |
| 6 | 分支 branch | Leader | risk.level | auto_dispatch 或 await_confirm | — |
| 7 | **人工确认 HITL** | Human（高风险） | 三方案对比 | approve / reject / choose_alt(plan_id) | 超时 300s → expired（不广播） |
| 8 | 广播 broadcast | Worker·广播 | 选定方案 | 中文广播文案（广播/短信/App 三通道） | 通道失败 → 记录并重试，失败通道不宣称成功 |
| 9 | 落库 memory | Leader | 全量结果 | L0–L3 + audit，state=dispatched | 先落库再置终态，保证可检索 |

## 关键分支

- **风险分支**（阶段 6）：`low / medium → auto_dispatch`（自动下发，无需人工）；`high → await_confirm`（挂起等 Human）。
- **编排分支**（整体）：`ReActAgent 成功(调≥3工具)` → 采用其轨迹；否则 `WorkflowAgent` 固定图；再否则 `规则 RULE_STEPS`。**三档共用同一算法，数值等价。**

## HITL 节点（阶段 7）细化

1. Leader 推送 `awaiting_confirm`，SSE 向 Human 展示三方案：最大出口利用率 / 预计疏散时长。
2. Human 决策：确认下发（可指定 plan_id）/ 驳回（记 reason）/ 采用备选。
3. 选择备选 → 按该方案**重算广播与解释**，`decision.plan_id` 记录实际采用方案。
4. 超时 300s → `expired`，不广播。
5. 全部动作写 `audit`（操作人 / 理由 / 采用方案）。

## 重试与幂等

- Worker 单步失败：仅重试该步一次，仍失败则整级降级（ReAct→Workflow→规则），**整段失败轨迹丢弃**，不污染前端。
- 事件 id 唯一；工作流/工具注册用唯一 id 且跑完释放，避免进程级资源表串号（见主仓 `docs/decisions.md §9`）。
- 同一事件重复确认只接受一次（后端状态机 `awaiting_confirm → dispatched`，重复请求 409）。
