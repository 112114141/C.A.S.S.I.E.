# CASSIE 应急疏散指挥团（cassie-emergency-command-team）

> 类型：专家团（agent_group）｜ 来源：创意 PPT 第 3 页四模块 **19 个 Agent**
> 命名：CDM 7 / DSM 4 / PAS 5 / SMH×2 3，`leader` 由 **CDM·风险分级兼任总控**（计入 CDM 7）。

## 1. 用途

把一次突发事件（楼层 + 坐标 + 类型 + 严重度 + 人流倍率）交给指挥团，
按 **感知 → 威胁评估 → 路线规划 → 防踩踏分流 → 风险分级 → 人工确认 → 广播 → 记忆** 的协作链，产出一份可核验的疏散决策建议。
高风险必须挂起等值班员确认（HITL），**不自动下发**。

## 2. 成员分工（19 角色）

| 模块 | 角色（目录） | 职责 | 运行时落地（如实） |
| --- | --- | --- | --- |
| CDM | `leader`（风险分级/总控） | 定级、决定分支、汇总 | ✅ `step_risk` / `grade_risk` + orchestrator 分支 |
| CDM | `cdm-perception` 环境感知融合 | 态势快照、危险半径输入 | ✅ `step_perception` / `read_venue`（+`step_threat`） |
| CDM | `cdm-routing` 路线规划 | 多源 Dijkstra | ✅ `step_routes` / `plan_routes` |
| CDM | `cdm-plan-gen` 方案生成 | min-max 三方案 | ✅ `step_flow` / `optimize_flow` |
| CDM | `cdm-plan-compare` 方案比选 | 三方案对比与推荐 | ✅ 三方案数据 + 前端切换（无独立函数） |
| CDM | `cdm-conflict` 冲突消解 | 争用冲突消解 | 🟡 由 min-max 优化承担 |
| CDM | `cdm-explain` 决策解释 | 可核验中文解释 | ✅ `explain_text` |
| DSM | `dsm-log` / `dsm-summary` / `dsm-evolution` / `dsm-history` | 日志/摘要/自演进/历史学习 | ✅ L0/L1/L3；🟡 自演进为参数级简化 |
| PAS | `pas-copy` / `pas-broadcast` / `pas-community` / `pas-device` / `pas-rescue-comm` | 文案/播报/小区广播/设备发布/救援通信 | ✅ 文案+语音；🟡 小区广播模拟；⬜ 设备发布/救援通信 P2 预留 |
| SMH | `smh-standby` / `smh-wake` / `smh-diag` | 待机/唤醒/互诊断 | ✅ 待机/唤醒为前端状态灯；⬜ 互诊断 P2 |

> 说明：19 个角色在专家团资产中**一一对应**（每个角色独立 persona）；DEMO 运行时真实落地核心子集，
> 其余为前端模拟/状态展示/P2 预留（与 `docs/decisions.md` §0、§3.5 一致）。

## 3. 怎么用

```bash
# 无 LLM 直接跑一次（复用本仓 core 算法，输出与 POST /api/events 同构）
python run_team.py --floor 1 --x 34 --y 14 --severity 0.35 --crowd 1.0 --pretty
python run_team.py --floor 2 --x 20 --y 9 --severity 0.85 --crowd 1.4

# 自测
python -m pytest tests/test_team.py -q
```

也可把本包放到 JiuwenSwarm 的专家团目录安装后在「专家 → 我的专家 → 专家团」使用（当前按团队要求仅仓库备稿，不写本地目录、不发布 Hub）。

## 4. 示例提问

- 「1F 合教二发生火灾（严重度 0.35），请指挥团给出疏散决策。」
- 「2F 机房火灾（严重度 0.85，人流 1.4 倍），请出主方案和两个备选，并说明是否需要人工确认。」

## 5. 限制

- 算法是工程近似（Dijkstra + min-max + 经验时间），非 CFD/社会力仿真；
- 设备发布、救援通信、SMH 互诊断为 P2 预留，不在 DEMO 运行时；
- 运行时核心子集见上表 `✅/🟡/⬜`，不宣称 19 个都在跑。
