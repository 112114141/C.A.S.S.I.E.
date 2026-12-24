# CASSIE 生态资产补齐计划（备稿）

> 目标：把「我们自己的专家团、插件/工具包、专家、连接器」做成**规范、可独立运行、真正用在 CASSIE 项目里**的生态资产。
> 形态：源码放本仓 `ecosystem/`，随 DEMO 提交包分发；**不写入 `~/.jiuwenswarm` 内部目录、不发布到 Swarm Skills Hub（阶段性备稿）**。
> 既有：Skill `cassie-evacuation-router`、SwarmSkill `cassie-emergency-swarm`（已完成）。本计划补齐其余类型。

## 0. 质量原则（Definition of Done，每个资产都要过）

1. **规范**：结构与字段严格遵循官方包规范（plugin=`manifest.json(package_type=plugin)`；专家团=`agent_group` package-spec；专家=`agent_template`）。
2. **可独立运行**：有可直接跑的入口（CLI/脚本）或可被加载校验通过（`RESULT: PASS`）。
3. **与项目一致**：复用 `backend/app/core` 同一套算法，数值/流程与 DEMO 对得上（附对照测试）。
4. **有测试**：至少 1 个自动化测试（pytest），关键路径跑通。
5. **有文档**：README/SKILL 写清功能、输入输出、用法、限制、复用价值。
6. **登记**：写入 `ecosystem/ASSETS.md` 与 `ecosystem/ecosystem_report.md`（附路径/集成点/验收结论）。
7. **诚实**：未发布就标“备稿”，不伪造链接与运行效果。

## 1. 资产矩阵（目标态）

| # | 资产 | 类型 | 规范 | 仓库路径 | 用在项目里（集成点） | 验收 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `cassie-emergency-command-team` | 专家团 agent_group | package-spec（根 manifest + `agents/<role>` + leader AGENT.md） | `ecosystem/agent-groups/cassie-emergency-command-team/` | **按创意 PPT 四模块 19 个 Agent 建角色**（CDM 7 / DSM 4 / PAS 5 / SMH 3；leader=CDM 风险分级兼总控，计入 CDM 7）；`run_team.py` 用本仓 core 跑核心子集，产出同 `POST /api/events`；运行时/资产层边界见 §3.1 映射表 | 结构校验 PASS；`run_team.py` 场景 B 得 level=high、三方案与 skill/API 一致；19 角色齐全 |
| 2 | `cassie-emergency-toolkit` | 插件/工具包 plugin | plugin manifest（`tools[]`/`skills[]`） | `ecosystem/plugins/cassie-emergency-toolkit/` | 6 个算法工具（Tool 子类，内部复用 core）+ `venue_connector` 工具；后端可选加载开关 `CASSIE_TOOLKIT_FROM_PLUGIN=1`（默认关，回归不变）；`examples/run_toolkit.py` 无 LLM 串联跑通 | manifest 字段齐全、tools 可 import；run_toolkit 输出与 skill/API 一致；开关下后端跑通一次 |
| 3 | `cassie-evacuation-expert` | 专家 agent_template | agent_template（manifest + persona） | `ecosystem/experts/cassie-evacuation-expert/` | 单点研判专家（威胁评估+分级知识库，引 GB50016 阈值）；可被专家团复用为 assessment 角色 | 结构符合；persona 有真实知识来源；示例问答 run |
| 4 | `cassie-venue-connector` | 连接器 connector | plugin 内 tool 或独立脚本 | `ecosystem/connectors/cassie-venue-connector/` | 任意简化房间表/JSON → CASSIE venue 标准结构 → 直接喂 skill/plugin | 转换样例 + 与内置 venue 结构一致 + 测试 |
| 5 | `cassie-evacuation-router` | Skill | SKILL.md+CLI | `ecosystem/skills/`（已完成） | 独立分流算法 CLI，plugin 可挂为内置 skill | 3 tests 通过（已完成） |
| 6 | `cassie-emergency-swarm` | SwarmSkill | SKILL+workflow+example | `ecosystem/swarm-skill/`（已完成） | 多 Agent 协作协议文档 | 完成（已完成） |

## 2. 批次与顺序（先做 1、2）

- **S1 专家团**（先做）：结构 → persona/AGENT → run_team → 校验 → 测试。
- **S2 插件/工具包**（先做）：先用 1 个工具做 `Tool` 子类最小冒烟（确认接口），再铺 6 工具 + venue 连接器 → manifest → run_toolkit → 后端可选加载 → 测试。
- **S3 专家**：agent_template + persona + 示例 run。
- **S4 连接器**：converter + 测试（若已并入 S2 的 `venue_connector` 工具，则 S4 只补独立 CLI 与样例）。
- **S5 收口**：`ecosystem/ASSETS.md` 登记表 + `ecosystem_report` 更新 + 提交包目录 + `make_submission.py` 校验这些资产存在可自测 + 全量回归。

## 3. S1 专家团 · 详细设计（按创意 PPT 四模块 19 个 Agent）

**角色来源**：创意 PPT 第 3 页架构——CDM 7 + DSM 4 + PAS 5 + SMH×2 3 = **19 个 Agent**（规格书 §2.4.1）。
专家团按这 19 个角色逐一建 persona；`leader` 由 CDM·风险分级兼任总控（计入 CDM 7），因此共 19 个角色目录（与 PPT 一一对应）。

**目录**（遵循 package-spec）：

```
ecosystem/agent-groups/cassie-emergency-command-team/
├── manifest.json            # package_type=agent_group, name=目录名, agents=[leader + 其余18], instruction=协作规则
├── README.md                # 用途/19 角色分工/输入输出/运行时边界/限制/示例提问
├── run_team.py              # 无 LLM 也能跑：用本仓 core 跑核心子集，输出与 /api/events 同结构
├── tests/test_team.py       # 场景 B → level=high；三方案与 skill 一致；19 角色目录齐全
├── agents/
│   ├── leader/                        # CDM·风险分级（兼总控/分支）——package-spec 要求的 leader
│   ├── cdm-perception/                # CDM·环境感知融合
│   ├── cdm-plan-gen/                  # CDM·方案生成
│   ├── cdm-plan-compare/              # CDM·方案比选
│   ├── cdm-conflict/                  # CDM·冲突消解
│   ├── cdm-routing/                   # CDM·路线规划
│   ├── cdm-explain/                   # CDM·决策解释
│   ├── dsm-log/  dsm-summary/  dsm-evolution/  dsm-history/                 # DSM 4
│   ├── pas-copy/ pas-broadcast/ pas-rescue-comm/ pas-community/ pas-device/ # PAS 5
│   └── smh-standby/ smh-diag/ smh-wake/                                     # SMH 3
└── skills/                            # 共享技能（可挂 cassie-evacuation-router）
```

### 3.1 19 角色 ↔ DEMO 运行时映射（如实标注边界）

> 原则：**专家团资产覆盖 PPT 全部 19 角色**（每个角色有独立 persona）；**DEMO 运行时真实落地其中核心子集**，
> 其余为前端状态展示 / 前端模拟 / P2 预留（与 `docs/decisions.md` §0、§3.5 一致，不宣称“19 个都在跑”）。

| PPT Agent | 模块 | DEMO 运行时真实落地 | 专家团角色目录 |
| --- | --- | --- | --- |
| 风险分级 | CDM | ✅ `step_risk` / `grade_risk`（高风险触发确认） | `leader`（兼总控/分支） |
| 环境感知融合 | CDM | ✅ `step_perception` / `read_venue` | `cdm-perception` |
| 路线规划 | CDM | ✅ `step_routes` / `plan_routes`（Dijkstra） | `cdm-routing` |
| 方案生成 | CDM | ✅ `step_flow` / `optimize_flow`（min-max） | `cdm-plan-gen` |
| 方案比选 | CDM | ✅ 三方案对比（main/alt1/alt2）+ 前端方案切换 | `cdm-plan-compare` |
| 冲突消解 | CDM | 🟡 由 min-max 分流优化承担（无独立模块，如实标注） | `cdm-conflict` |
| 决策解释 | CDM | ✅ `explain_text`（决策解释文案） | `cdm-explain` |
| 日志管理 | DSM | ✅ `memory.py` L0 `raw_logs` | `dsm-log` |
| 事件摘要 | DSM | ✅ `memory.py` L1 `event_summaries` | `dsm-summary` |
| 自演进 | DSM | 🟡 参数级自演进 `core/drills.py`（简化实现，文档已标注） | `dsm-evolution` |
| 历史学习 | DSM | ✅ L3 `venue_profiles` + `/api/history` 历史参照 | `dsm-history` |
| 文案生成 | PAS | ✅ `pipeline.broadcast_text` | `pas-copy` |
| 广播播报 | PAS | ✅ 前端 `speechSynthesis`（依赖中文语音包，未全机型验证） | `pas-broadcast` |
| 小区广播 | PAS | 🟡 前端模拟通道（广播/短信/App，模拟） | `pas-community` |
| 设备发布 | PAS | 🟡 前端模拟 / P2 预留（无硬件） | `pas-device` |
| 救援通信 | PAS | ⬜ P2 预留接口（未实现，如实标注） | `pas-rescue-comm` |
| 待机管理 | SMH | ✅ 前端状态灯 `standby`（状态展示） | `smh-standby` |
| 唤醒 | SMH | ✅ 前端状态灯 `awake/emergency/recovering`（状态展示） | `smh-wake` |
| 互诊断 | SMH | ⬜ P2 预留（`decisions` §3.5：DEMO 阶段前端状态展示为部署形态） | `smh-diag` |

> 运行时有 19 角色中的核心子集真跑（CDM 7 全部有对应 + DSM 3 + PAS 2 + SMH 2 状态展示），角色无“空壳”：每个 persona 写清输入/方法/交付格式/不确定性处理。

**协作 instruction（写进根 manifest）**：leader（CDM·风险分级/总控）澄清事件并分派；CDM 角色做感知融合→路线规划→方案生成/比选/冲突消解→风险分级→决策解释；DSM 角色记录、摘要、历史学习与自演进；PAS 角色按选定方案生成文案并多通道下发；SMH 角色负责待机/唤醒/互诊断（部署形态）；成员只依据工具/算法结果，不编造数值；高风险必须挂起等人工确认。

**用在项目里**：
- `run_team.py` 复用 `backend/app/core`（`DecisionRun`），跑核心子集（perception→threat→routing→flow→risk→broadcast），输出与 `POST /api/events` 同构 JSON；场景 B 应为 `level=high`、主/备方案利用率与 `cassie-evacuation-router` 一致（对照测试断言）。
- 答辩时作为「多 Agent 协作」演示形态，与 PPT 第 3 页四模块 19 Agent 一一对应；说明 DEMO orchestrator 的 11 步流水线 = 该团核心子集协作协议的代码实现（一份协议，两种呈现：团队包 / 运行时）。

**校验（不写内部目录）**：用 `agent-group-creator/scripts/register_group.py <path> --validate-only` 做结构校验，要求 `RESULT: PASS`；**不执行注册**（避免写入 `~/.jiuwenswarm`）。

## 4. S2 插件/工具包 · 详细设计

**目录**（遵循 plugin manifest，参考本机 `coding-guard`）：

```
ecosystem/plugins/cassie-emergency-toolkit/
├── manifest.json            # package_type=plugin, tools=[6 算法工具 + venue_connector], skills=[cassie-evacuation-router?]
├── README.md
├── avatars/avatar.png
├── tools/
│   ├── read_venue_tool.py
│   ├── assess_threat_tool.py
│   ├── plan_routes_tool.py
│   ├── optimize_flow_tool.py
│   ├── grade_risk_tool.py
│   ├── draft_broadcast_tool.py
│   └── venue_connector_tool.py
├── examples/run_toolkit.py  # 无 LLM 串联 6 工具跑一次，打印关键结果
└── tests/test_toolkit.py    # 工具可 import、单工具输出、串联结果与 core 一致
```

- 每个工具类继承 `openjiuwen.core.foundation.tool.Tool`（参照 `coding-guard/tools/security_review_tool.py` 的 Tool 子类范式），内部调用 `backend/app/core` 的纯算法，**不复制算法**，避免与 DEMO 数值漂移。
- `manifest.json` 的 `tools[]` 每项 `{file, class, display_name{zh,en}, display_description{zh,en}}`；`id/name/description/category/display_name/quick_inputs/tags` 齐全。

**用在项目里**：
1. `examples/run_toolkit.py` 证明工具包**脱离 Web/LLM 可用**；
2. 后端加可选加载器 `backend/app/agents/plugin_toolkit.py`：`CASSIE_TOOLKIT_FROM_PLUGIN=1` 时从插件包加载工具替换内联封装（同一实现），**默认关闭**，保证既有 37 tests 不受影响；
3. 工具包作为“可复用工具 + 连接器”供其他 agent/项目加载。

**先冒烟再铺开**：S2 第一步先写 1 个 `read_venue_tool.py`，确认 `Tool` 子类可实例化、`ToolCard` 可注册，再批量铺其余 6 个，降低接口风险。

## 5. S3 专家 / S4 连接器 · 要点

- **专家 cassie-evacuation-expert**：`agent_template` 包（manifest + persona/）。persona 写清：威胁评估口径（R=R0(0.5+s)(1+0.3vt)）、分级阈值（score≥0.75 / severity≥0.75且密度>4 / 距出口<15m）、引用 `docs/references.md §1` 的 GB50016 条款；输出“结论+依据+置信度+不确定项”。用在项目里：单点研判示例 `example_q&a`，并可被专家团 assessment 角色复用。
- **连接器 cassie-venue-connector**：`convert.py`（简化房间表/JSON → venue 标准结构，字段校验 + 面积/锚点/楼层归一），输出可直接被 `skill.py --venue` 吃；附 `sample_input` 与对照测试。也可作为 S2 的 `venue_connector` 工具复用同一实现。

## 6. 提交包与登记（S5）

- 目录统一：`ecosystem/{skills,swarm-skill,agent-groups,plugins,experts,connectors}` + `ecosystem/ASSETS.md`。
- `ecosystem/ASSETS.md`：资产名/类型/路径/规范/集成点/测试命令/验收结论/发布状态（备稿）。
- `ecosystem_report.md` 二、生态贡献：逐资产登记（功能/适用场景/复用价值/路径/使用说明）。
- `scripts/make_submission.py`：增加存在性 + 自测校验（skill tests、toolkit imports、team validate-only）。
- 全量回归：`pytest`（backend 57 passed 保持）、各资产自测、前端 build。

## 7. 边界（不做 / 需确认）

- **不做**：发布 Swarm Skills Hub / AtomGit；写入 `~/.jiuwenswarm` 内部目录（除你另行要求“装到本机”）。
- **不伪造**：发布状态一律“备稿”；不写假链接。
- **需你确认**：① 资产署名/团队名（manifest author）；② 是否允许我运行 `register_group.py --validate-only`（只读校验）；③ 专家团与插件的英文展示名是否用我给的名字（Command Team / Emergency Toolkit）。
