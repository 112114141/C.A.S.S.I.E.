# cassie-emergency-swarm · 一次完整运行样例

> 场景 B：**2F 现代管理实验中心机房火灾 · 高风险**（`floor=2, x=20, y=9, type=fire, severity=0.85, crowd_scale=1.4, floors=[2,3]`）。
> 下方轨迹与主仓 DEMO 真机日志一一对应：真机 ReAct 一次事件 **10 步、工具调用 6 次、模型调用 7 次、无补算**。
> 数值取自 DEMO 实测（`/api/events/{id}` 与前端确认弹窗），可按 `docs/decisions.md` 复算。

## 轨迹（component = openjiuwen ReActAgent，除非另注）

```
#1 感知    read_venue      Leader 说：先确认本层与相邻层在楼人数、出口容量
          → 观察：2F/3F 共 N 个区域、在楼人数、4 组出口容量(480/400/80/80)
#2 威胁    assess_threat   说：用 R=R0(0.5+s)(1+0.3vt) 算危险半径与暴露人群
          → 观察：半径 R、受影响节点数、暴露人数
#3 路径    plan_routes     说：多源 Dijkstra 求各区到出口的最短可用路径
          → 观察：可达区域数、被封锁区域（火场核心 2 间不可达，属预期）
#4 分流    optimize_flow   说：min-max 优化，压最大出口利用率，产三方案
          → 观察：initial_max_utilization→main / alt1 / alt2
#5 分级    grade_risk      说：0.4严重度+0.3密度+0.2暴露比+0.1距出口 → 等级与置信度
          → 观察：level=high（severity≥0.75 且密度高 / 距最近出口<15m），置信度 xx%
#6 分支    branch_decision 说：高风险必须人工确认后才下发
          → 观察：branch = await_confirm
── HITL ── 事件 state=awaiting_confirm，状态灯 emergency，前端弹窗三方案对比：
     主方案   最大出口利用率 0.86 / 预计疏散 10.8 min
     备选 1   0.15 / 11.5 min（单门集中，极端对比）
     备选 2   0.74 / 11.7 min（就近分配，保守解）
   操作人「值班员-01」选择【确认下发 · 主方案】
#7 下发    auto_dispatch   说：按主方案生成广播并多通道下发
          → 观察：广播出口顺序、三通道下发
#8 摘要    （AI 决策摘要）  说：灾害位置与规模 / 主方案利用率与时长 / 风险等级 / 是否人工确认
── 落库 ── L0–L3 + audit 写入，state=dispatched；/api/history 可检索
```

## 与主仓的对应关系

| 样例步骤 | 主仓代码 |
| --- | --- |
| Leader 自主选工具 / 轨迹回调 | `backend/app/agents/cdm.py`、`trace.py` |
| 6 个算法工具 | `backend/app/agents/tools.py`（read_venue/assess_threat/plan_routes/optimize_flow/grade_risk/draft_broadcast） |
| 固定图降级（无 LLM 时 11 步） | `backend/app/agents/flow.py`（WorkflowAgent） |
| 高风险挂起与确认 | `backend/app/core/orchestrator.py` + `frontend/src/ConfirmDialog.tsx` + `POST /api/events/{id}/confirm` |
| 方案与广播文案 | `backend/app/core/pipeline.py`（`broadcast_text` / `explain_text`） |
| 记忆与审计 | `backend/app/core/memory.py`（SQLite 四层 + audit） |

## 说明

- 上面弹窗的 0.86 / 0.15 / 0.74 与 10.8 / 11.5 / 11.7 min 是 DEMO 实测值（CDP 验收报告），用于展示「三方案对比 + 人工选择」的真实交互；换建筑/参数后由算法重算，不写死。
- 火场核心 2 间房不可达是**预期**（火源封锁），轨迹会如实标记 blocked，不冒充有路径。
- 无 LLM 环境（`CASSIE_NO_LLM=true`）下同一事件走 `WorkflowAgent` 11 步、数值一致，可用于评委离线复现。
