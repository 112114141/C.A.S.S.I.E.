# 生态使用与贡献说明

> 团队：四校联盟CASSIE ｜ 作品：C.A.S.S.I.E. 应急疏散中央自主决策 ｜ 更新：2026-12-11（Day6 完成 openjiuwen 真接入）；2026-12-12 对照 AtomGit 官方仓 `openJiuwen/agent-core`（0.1.22）核对 API、验证官方 HITL Rail

## 一、生态使用情况

### 1.1 使用的 openJiuwen 框架能力

运行版本：**openjiuwen 0.1.22**（`/api/health` 的 `openjiuwen` 字段实证）。

| openJiuwen 组件 | 在 CASSIE 中承担的职责 | 代码位置 |
| --- | --- | --- |
| `ReActAgent` + `AgentCard` + `ReActAgentConfig` | 主决策智能体：由 LLM 自主决定「下一步调哪个工具」，把固定流程变成可推理的编排 | `backend/app/agents/cdm.py:48`、`:68` |
| `AgentCallbackEvent.AFTER_MODEL_CALL` / `AFTER_TOOL_CALL`（rail 回调） | 采集模型思考与工具调用结果，转成前端 SSE 轨迹（思考 / 工具 / 观察三元组） | `backend/app/agents/cdm.py:87`、`:88`；`backend/app/agents/trace.py:35` |
| `ToolCard` + `LocalFunction` | 把 6 个疏散算法封装成可被模型调用的工具（9 张卡含 3 个分支骨架） | `backend/app/agents/tools.py:88`、`:89` |
| `Runner.resource_mgr.add_tool(..., refresh=True)` | 把工具注册进框架资源表；`refresh=True` 保证每次事件用本次 `DecisionRun` 闭包 | `backend/app/agents/cdm.py:58` |
| `Runner.run_agent` | 驱动 ReActAgent 与 WorkflowAgent 执行（含超时保护） | `cdm.py:89`、`flow.py:144` |
| `Workflow` + `WorkflowCard` + `Start`/`End`/`EndConfig` | 确定性编排图：感知→威胁→路线→分流→分级→分支→广播 | `backend/app/agents/flow.py:34`、`:41` |
| `WorkflowComponent`（自定义节点基类） | 每个算法步骤作为图节点，节点内直接算算法并回写轨迹 | `flow.py:44` 起的 `Stage` 类 |
| `add_conditional_connection`（条件边） | 按风险等级路由到「自动下发」或「待人工确认」 | `flow.py:106` 的 `router`、`:109` |
| `WorkflowAgent` | 把上述图交给智能体托管执行，失败时回退 `Runner.run_workflow` | `flow.py:138`、`:149` |
| `Runner.resource_mgr.remove_workflow` / `remove_agent` | 每事件唯一 id，跑完释放，避免进程级资源表膨胀/串号 | `flow.py:153`、`:154` |
| `Runner.run_workflow`（降级路径） | `WorkflowAgent` 不可用时的兜底执行器 | `flow.py:149` |
| `ConfirmInterruptRail` / `AskUserRail`（官方 HITL，`openjiuwen.harness.rails`） | 敏感工具执行前的人工确认（`result_type="interrupt"` → `InteractiveInput` 恢复）；本项目已验证可注册到 core `ReActAgent`，运行时高风险确认仍用自研多方案 `ConfirmDialog`（如实标注边界，见 `docs/decisions.md` §1 微调2、§11） | `backend/tests/test_confirm_rail.py`（3 passed） |

### 1.2 接入方式及调用链路

**主链路（真 LLM，ReActAgent）**

```
前端「场景 A/B」→ POST /api/events            (backend/app/api/events.py)
  → orchestrator._run 事件线程              (backend/app/core/orchestrator.py:132)
    → agents.engine.run_decision(run, emit) (backend/app/agents/engine.py:87)
      → cdm.build_agent(run)                (tools.py:39 生成 9 张 ToolCard → add_tool refresh=True)
      → ReActAgent 循环：模型选工具 → 工具算算法 → 回调收集轨迹
      → trace.finish() 产出「AI 决策摘要」
    → 缺步补算 _fill_missing()               (engine.py:72，如实标「（补算）」)
  → SSE /api/events/{id}/stream → 前端 AgentTrace（每步带生态组件徽章）
```

**降级链路（无 LLM / 模型超时 / 调用不足 3 次工具）**

```
engine.run_decision → flow.run_workflow → WorkflowAgent（唯一 flow id）→ 失败则 Runner.run_workflow
  → 仍失败 → RULE_STEPS 纯规则兜底（component = rule-fallback）
```

三级引擎共用同一套算法（`backend/app/core/pipeline.py` 的 `DecisionRun`），因此**降级只影响「谁来编排」，不影响数值结果**。

**事件循环**：事件跑在 FastAPI 的普通线程里，没有 current event loop，`asyncio.run` 会报
`There is no current event loop in thread 'Thread-1 (_run)'`；`backend/app/agents/runtime.py:20` 建了一个常驻
daemon loop，统一用 `run_coroutine_threadsafe` 提交（`runtime.py:31`），ReAct 与 Workflow 都走它。

### 1.3 使用生态能力前后的效果或效率变化

| 维度 | 接入前（Day5 纯规则流水线） | 接入后（Day6 ReActAgent + WorkflowAgent） |
| --- | --- | --- |
| 编排方式 | 代码写死 11 步流水线 | 模型自主选择工具顺序，可解释「为什么先算危险半径再算路径」 |
| 轨迹可信度 | 只有固定文案 | 模型思考（AFTER_MODEL_CALL）+ 工具真实出入参（AFTER_TOOL_CALL）双证据 |
| 降级能力 | 无（崩了就是崩了） | 三级降级：ReAct → WorkflowAgent → 规则；失败轨迹整段丢弃不污染 UI |
| 界面可见性 | 无 | 每步生态组件徽章 + 事件卡片「引擎 react · 工具调用 6 · 模型调用 7」 |
| 自演进 | 无 | `POST /api/drills`：3 轮人流各跑一遍，超预警线演进参数并**复跑校验，无改善即回滚** |

实测证据（2026-12-11）：

- 真机 ReAct（本机 DeepSeek 网关）：一次事件 **10 步、工具调用 6 次、模型调用 7 次**，无补算步，`degraded=false`；
  轨迹第 1–7 步组件标 `ReActAgent`，第 6 步 `branch_decision`、第 7 步 `auto_dispatch` 走分支。
- 降级（`CASSIE_NO_LLM=true`）：同一事件 11 步，前 8 步组件标 `WorkflowAgent`，数值与真机一致。
- 回归：`pytest` **57 passed, 1 skipped**（默认走确定性引擎，7.9s 可重复）；真机链路
  `CASSIE_LIVE_LLM=1 pytest tests/test_react_live.py` **1 passed in 78s**。
- 演练：3 轮（×1.0/×1.25/×1.5）最大出口利用率 0.900→0.897（1F，-0.33%，R2 因参数场景级而上升已在 UI 明示）；
  3F 场景曾达 **0.898→0.885（-1.45%，均值 -2.24%）**，演进两处出口并保留。

**未使用的生态能力（如实说明）**：`JiuwenMemory` 未接入。L0–L3 记忆层当前是自研 SQLite 实现
（`backend/app/core/memory.py`，WAL + 审计表），接口上预留了替换点（`memory.py:8` 注释）；理由是 DEMO 需要
跨进程持久化、SQL 审计查询与 `/api/history` 历史参照，接入官方记忆服务会引入额外部署依赖，放在
「部署方案确定后」的后续工作里。

### 1.4 官方文档核对（2026-12-12）

- 来源：AtomGit 官方仓 **`openJiuwen/agent-core`**（https://atomgit.com/openJiuwen/agent-core），openjiuwen
  **0.1.22**，核对时 HEAD `6b29a03`；官网 https://www.openjiuwen.com 。网页正面被 WAF 拦（HTTP 418），
  改用 `git clone` 读取源码与 `docs/zh`。
- 核对范围：`智能体/构建ReActAgent`、`智能体/构建WorkflowAgent`、`高阶用法/人机交互`
  （`ConfirmInterruptRail`/`AskUserRail`）、`高阶用法/异步回调框架`、`高阶用法/执行器Runner`、
  `高阶用法/Checkpointer检查点机制`、`智能体团队`、`自演进`。
- 结论：本文所用 API 与官方 README 一致；与官方有两点差异已如实说明——① `JiuwenMemory` 未接入
  （自研 SQLite 等价，替换点已留）；② 高风险确认运行时用自研 `ConfirmDialog`（官方 `ConfirmPayload`
  只有 `approved/feedback`，不支持多方案选择），官方 Rail 已用单测验证可接入。详见 `docs/references.md` §5、
  `docs/decisions.md` §11。

## 二、生态贡献情况

### 2.1 贡献的生态资产

- **Skill `cassie-evacuation-router`（可独立运行的算法技能，规格 §9.1 必做）**：`ecosystem/skills/cassie-evacuation-router/`
  （`SKILL.md` + 独立 CLI `skill.py` + `requirements.txt` + `tests/test_skill.py`）。不依赖 FastAPI/LLM，吃 `venue.json + 事件` 吐三方案 + 风险分级；
  单测 **3 passed**。复用价值：任何「图上人群多出口分流」场景可用（商场 / 地铁 / 场馆应急疏散）。
- **SwarmSkill `cassie-emergency-swarm`（多 Agent 协作流程，规格 §9.2 必做）**：`ecosystem/swarm-skill/cassie-emergency-swarm/`
  （`SKILL.md` + `workflow.md` + `example_run.md`）。Leader(CDM) + Worker(感知/评估/规划/广播) + Human(HITL) 的分工与交接协议，
  含阶段输入输出、失败重试、HITL 确认点定义，以及一次高风险运行的完整轨迹样例。
- **专家团 `cassie-emergency-command-team`（评分维度“专家团”，按创意 PPT 四模块 19 Agent）**：`ecosystem/agent-groups/cassie-emergency-command-team/`
  —— CDM 7 / DSM 4 / PAS 5 / SMH 3（`leader`=CDM·风险分级兼总控，计入 CDM 7），19 个角色各有 `manifest.json` + `persona/*.md` + README；
  `run_team.py` 无 LLM 跑核心子集，`tests/test_team.py` **3 passed**。如实说明：宿主 WorkSwarm 版本缺 `jiuwenswarm.agents.swarm.agent_group`，
  官方 `register_group.py --validate-only` 未能执行，目前是本地按 package-spec 的结构校验；运行时 19 角色映射（✅/🟡/⬜）见 README。
- **插件/工具包 `cassie-emergency-toolkit`（评分维度“插件/工具包”，含 venue 连接器）**：`ecosystem/plugins/cassie-emergency-toolkit/`
  —— 7 个 Tool（read_venue / assess_threat / plan_routes / optimize_flow / grade_risk / draft_broadcast / venue_connector），全部继承
  `openjiuwen.core.foundation.tool.Tool`、算法复用 `backend/core`；官方 `validate_plugin.py` **L0/L1/L2 全 PASS（7 tools 热加载）**；
  `tests/test_toolkit.py` **4 passed**；`examples/run_toolkit.py` 无 LLM 串联跑通，数值与 Skill 同源。
- **专家 `cassie-evacuation-expert`（评分维度“专家”，单 agent_template）**：`ecosystem/experts/cassie-evacuation-expert/`
  —— persona 四段式（威胁评估 / 风险分级 / GB 50016 条款对照 / 输出规范与边界）；官方 `validate_template.py` **L0/L1/L2 全 PASS**；可被专家团复用。
- **连接器 `cassie-venue-connector`（规格 §9.4 可选加分）**：`ecosystem/connectors/cassie-venue-connector/`
  —— `convert.py` 草稿 JSON → CASSIE 标准 venue（校验节点唯一/边端点/楼层/人数并补默认值）；**2 passed**，产出可被 `load_venue` 直接加载。
- **WorkSwarm 应用 `cassie-app`（标准应用形态：把 DEMO 装进比赛平台）**：
  `ecosystem/workswarm-app/cassie-app/` —— 入口页 + 同源代理服务端（`/_workswarm/status|shutdown`），
  已本机应用市场登记（`app_id=local-5249ea7557920c1566db1d7c`，v1.0.1）
  （iframe + WS 后端健康探测 + 可配后端地址 + 未启动时给 Docker/uvicorn 指引）；已安装到
  `~/.jiuwenswarm/application_plugins/`（重启生效），源码随提交包备稿。
- **资产登记表**：`ecosystem/ASSETS.md`（每个资产的路径/规范校验/自测/集成点/发布状态一览）。
- **9 张可复用 ToolCard 定义范式**（`backend/app/agents/tools.py`）：把「纯算法函数」封成模型可调工具时，参数 schema
  全部可省略（`_obj`、`tools.py:35`），工具名必须 ASCII（中文放 description），否则网关返回
  `Function name must contain only a-z, A-Z, 0-9, underscores and dashes`。
- **三级降级 + buffer 提交范式**（`engine.py:87`）：先写 buffer、整级成功才 flush，避免半截轨迹污染前端；
  模型少调工具时补算并标注，不伪装成模型输出。
- **WorkflowComponent 自定义节点范式**（`flow.py:44`）：节点内同步算算法 + 写回轨迹，条件边用 router 返回目标 id。
- **官方 HITL Rail 接入验证**（`backend/tests/test_confirm_rail.py`）：证明 `ConfirmInterruptRail` 能注册到 core
  `ReActAgent`，并完成 interrupt / approve / reject 三种决策（3 passed），供想做「敏感工具执行前确认」的团队直接参考。
- **本次踩到并规避的两个框架级坑**（已写入 `docs/decisions.md` 第 9 节，已作为 agent-core #4005 反馈）：
  1. 非主线程调用 `Runner.run_agent` 需要自建事件循环；
  2. `Runner.resource_mgr` 是进程级单例，同名 workflow / 工具会命中上一次注册的实例（闭包串号），
     表现为「第二个事件只有 3 步轨迹」；建议框架在 `add_*` 时给出显式覆盖语义或实例作用域提示。

### 2.2 上游 issue / PR（真实提交；按「与 CASSIE 的关系强度」分层，**均 OPEN 待审核，未声称已合并**）

我们在**构建 / 运行 CASSIE 时真实踩到的坑**，向 3 个上游仓（Apache-2.0）反馈了 6 个问题。为避免把环境噪声当技术贡献，下面只把 2 条**强相关**的展开讲透（附「触发现场 + 代码定位」），其余 4 条宿主运行时问题**降为脚注**。

#### 2.2.1 强相关（正文）：CASSIE 核心集成中真实踩到，且有代码 workaround

| 编号 | 标题 | 触发现场（CASSIE 里怎么撞到的） | 关系强度 | 代码定位 | 链接 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| agent-core #4005 (Issue) | Runner 同名 tool/workflow 静默复用 + 非主线程 run_agent 报 `no current event loop` | 同进程连续跑**两个事件**时，第 2 个事件只走 3 步、轨迹写进了已结束的上一个事件；在 `threading.Thread` 里跑 `Runner.run_agent` 直接抛 `There is no current event loop`。 | **强**（直接影响多事件可用性） | workaround 在 `backend/app/agents/runtime.py`（常驻 daemon loop + `run_coroutine_threadsafe`）+ 每事件随机 id / `remove_workflow`；详见 `docs/decisions.md §9` | https://github.com/openJiuwen-ai/agent-core/issues/4005 | OPEN |
| agent-core #4006 (PR·docs) | 文档补注：`ToolCard.name` 必须 ASCII `[a-zA-Z0-9_-]` | CASSIE 第一版工具用**中文名**，模型网关直接 `502 Function name must contain only a-z, A-Z, 0-9, underscores and dashes`；PR 示例直接引用我们 `backend/app/agents/tools.py`。 | **强**（从踩坑反哺文档） | `docs/decisions.md §9`（工具层：name 必须 ASCII，中文放 description） | https://github.com/openJiuwen-ai/agent-core/pull/4006 | OPEN · license/cla SUCCESS |

#### 2.2.2 脚注（环境相关）：CASSIE 部署到 WorkSwarm 宿主时遇到的运行时问题

> 以下 4 条是**宿主（agent-gateway / jiuwenswarm）运行时**问题，反馈给宿主仓；**不构成本作品算法贡献**，仅说明我们确实在真机跑通 CASSIE。关系强度：**环境相关**。
> - **#1313**（agent-gateway·Issue）：legacy `agent` 与 `profile/agent`/`domain/agent` 并存 → personal layout 冲突（把 CASSIE 应用/agent 装进本机 WorkSwarm 时触发）。[链接](https://github.com/openJiuwen-ai/agent-gateway/issues/1313) · OPEN
> - **#1318**（agent-gateway·PR）：修 #1313，合并 legacy `domain/<name>` 重复目录并建 junction。[链接](https://github.com/openJiuwen-ai/agent-gateway/pull/1318) · OPEN · CLA SUCCESS
> - **#16112**（jiuwenswarm·Issue）：0.2.11.beta1 supervisor 卡 `RUNTIME_WARMING`（agent_ready=False）而 worker 已服务 E2A、Gateway 不起 WebChannel（本机跑我们的 agent 时触发）。[链接](https://github.com/openJiuwen-ai/jiuwenswarm/issues/16112) · OPEN
> - **#16138**（jiuwenswarm·PR）：修 #16112，IPC 发布超时自动重启 worker 并暴露 recovery_reason。[链接](https://github.com/openJiuwen-ai/jiuwenswarm/pull/16138) · OPEN · CLA SUCCESS

> 说明：以上 issue/PR 均基于 openJiuwen 生态（Apache-2.0）真实提交，贡献者已签署 openJiuwen CLA；**全部为 OPEN，处于维护者审核中，未声称已合并或已采纳**。原始草稿（仅 agent-core #4005/#4006）见 `ecosystem/openjiuwen_issue_draft.md`。

### 2.3 使用说明与调用示例

```bash
# 1) 起后端（LLM 走 backend/.env；评委机器可设 CASSIE_NO_LLM=true 走降级）
cd backend && .venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 2) 看引擎状态（setting = auto/react/workflow/rule，last = 上次实际使用的引擎）
curl http://127.0.0.1:8000/api/engine

# 3) 触发一次事件（低风险 → 自动下发）
curl -X POST http://127.0.0.1:8000/api/events -H "Content-Type: application/json" \
  -d "{\"venue_id\":\"venue_school\",\"type\":\"fire\",\"floor\":1,\"x\":8.75,\"y\":9.5,\"severity\":0.35,\"crowd_scale\":1.0,\"floors\":[1,2]}"

# 4) 自演进演练（3 轮，超预警线演进参数并复跑校验）
curl -X POST http://127.0.0.1:8000/api/drills -H "Content-Type: application/json" \
  -d "{\"venue_id\":\"venue_school\",\"rounds\":3,\"floor\":3,\"x\":8.75,\"y\":9.5,\"type\":\"fire\",\"severity\":0.6}"
```

工具清单（9 张 ToolCard，名字即 `id`）：

| 工具 | 作用 | 对应算法 |
| --- | --- | --- |
| `read_venue` | 读取场所、本层房间数、在楼人数、出口容量 | `pipeline.py` step_perception |
| `assess_threat` | R=R0(0.5+s)(1+0.3vt)，输出半径/受影响节点/暴露人数 | `core/threat_model.py` |
| `plan_routes` | 多源 Dijkstra 搜索到各出口的可用路径 | `core/graph.py` |
| `optimize_flow` | min-max 出口分流优化（≤10 轮区域组转移） | `core/split_flow.py` |
| `grade_risk` | 0.4 严重度 + 0.3 密度 + 0.2 暴露比 + 0.1 出口距离，输出等级与置信度 | `core/risk_rules.py` |
| `draft_broadcast` | 按主方案生成中文广播与决策解释 | `pipeline.py` |
| `branch_decision` | 按风险等级选择分支（高风险→人工确认） | `flow.py:79` 节点 |
| `auto_dispatch` | 中/低风险自动下发 | `flow.py:85` 节点 |
| `await_confirm` | 高风险置为待人工确认（阻塞等待仍在 orchestrator 线程） | `flow.py:89` 节点 |

### 2.4 贡献资产使用说明

```bash
# Skill（独立 CLI，无需 Web / LLM；在本目录下运行）
cd ecosystem/skills/cassie-evacuation-router
python skill.py --floor 1 --x 34 --y 14 --severity 0.35 --pretty   # 低风险 → 三方案+风险
python skill.py --floor 2 --x 20 --y 9  --severity 0.85 --crowd 1.4  # 高风险
python -m pytest tests/test_skill.py -q                             # 3 passed

# SwarmSkill（流程定义 + 轨迹样例，供团队协作/复用参考）
cat ecosystem/swarm-skill/cassie-emergency-swarm/workflow.md
cat ecosystem/swarm-skill/cassie-emergency-swarm/example_run.md
```

> 发布状态（如实说明）：Skill 与 SwarmSkill 均已在本仓**就绪并自测通过**（备稿）；尚未发布到 Swarm Skills Hub / 公开仓库
> ——按团队安排「先只备稿」，发布需账号与审核，链接待发布后回填。
