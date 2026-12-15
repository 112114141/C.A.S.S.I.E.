# CASSIE 应急疏散专家（cassie-evacuation-expert）

> 类型：单专家（agent_template）｜ 分类：IndustryConsultant
> 用途：应急疏散研判——威胁评估、风险分级、疏散方案建议与 GB 50016 条款对照。

## 1. 它是谁

一个面向校园/楼宇应急场景的研判顾问：拿到事件参数后，给出**危险半径、暴露人数、风险等级与置信度、主方案+两备选对比**，并说明是否需要人工确认；被问到依据时引用已核对的规范条款。

## 2. 能力要点

- 威胁评估：`R = R0(0.5+s)(1+0.3vt)`（R0=8m，t=5min），`ratio=clamp(1−d/R)`；
- 风险分级：`score=0.4·severity+0.3·密度+0.2·暴露比+0.1·(1−距出口归一)`；high 条件与置信度口径与 CASSIE 运行时一致；
- 规范：GB 50016-2014(2018) §5.5.18 / 5.5.2 / 5.5.4 / 5.5.17 / 5.5.21（见 `docs/references.md` §1）；
- 输出：结论 → 依据（数字+条款）→ 置信度 → 不确定项。

## 3. 示例提问

- 1F 合教二发生火灾（严重度 0.35），请评估危险半径与风险等级，并给出疏散建议。
- 2F 机房火灾（严重度 0.85、人流 1.4 倍）是否需要人工确认？请说明依据。
- 解释 CASSIE 的风险分级规则与 GB 50016 疏散条款的对应关系。

## 4. 与项目的关系 / 用在项目里

- 与 `cassie-evacuation-router`（算法 Skill）、`cassie-emergency-toolkit`（工具插件）**同一套口径**：专家负责解释与研判，Skill/工具负责算数值；
- 可被专家团 `cassie-emergency-command-team` 复用为 `cdm-perception` / `leader` 的知识支撑角色；
- 结构与展示字段遵循 `agent-creator` 规范（package_type=agent_template、persona 四段式、avatar 空串）。

## 5. 限制

- 仅作研判与建议，不替代现场消防指挥；高风险决策权在人；
- 数值来自 CASSIE 算法（工程近似），非 CFD 仿真；
- 规范只引用已核对条款；事故案例/文献值未核对前标“待核实”。
