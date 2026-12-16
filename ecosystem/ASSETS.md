# CASSIE 生态资产登记表（备稿）

> 团队：四校联盟CASSIE ｜ 更新：2026-12-15 ｜ 状态：**仓库 + 提交包内备稿，未发布 Hub**
> 所有资产复用 `backend/app/core` 同一套算法，与 DEMO 数值同源；发布状态如实标注。

| 资产 | 类型 | 仓库路径 | 规范 / 官方校验 | 自测 | 用在项目里 | 发布状态 |
| --- | --- | --- | --- | --- | --- | --- |
| `cassie-evacuation-router` | Skill | `ecosystem/skills/cassie-evacuation-router/` | SKILL.md + CLI `skill.py` | **3 passed** | 独立分流算法 CLI；被专家团/工具包以同一口径对照 | 备稿（未发 Hub） |
| `cassie-emergency-swarm` | SwarmSkill | `ecosystem/swarm-skill/cassie-emergency-swarm/` | SKILL.md + workflow.md + example_run.md | 文档完整 | 多 Agent 协作协议；与 orchestrator 9 步对应 | 备稿 |
| `cassie-emergency-command-team` | 专家团 agent_group | `ecosystem/agent-groups/cassie-emergency-command-team/` | 按 `agent-group-creator` package-spec（19 角色：CDM7/DSM4/PAS5/SMH3）；**官方 `register_group.py` 因宿主 WorkSwarm 缺 `jiuwenswarm.agents.swarm.agent_group` 未能执行**，仅本地结构校验 | **3 passed** | `run_team.py` 无 LLM 跑核心子集；19 角色 ↔ 运行时映射表 | 备稿 |
| `cassie-emergency-toolkit` | 插件 plugin（7 Tool） | `ecosystem/plugins/cassie-emergency-toolkit/` | 官方 `validate_plugin.py`：**L0/L1/L2 全 PASS（7 tools 热加载）** | **4 passed** | `examples/run_toolkit.py` 串联；算法与 core/Skill 一致 | 备稿 |
| `cassie-evacuation-expert` | 专家 agent_template | `ecosystem/experts/cassie-evacuation-expert/` | 官方 `validate_template.py`：**L0/L1/L2 全 PASS** | 校验通过 | 研判 persona（威胁评估/分级/GB 50016）；可被专家团复用 | 备稿 |
| `cassie-venue-connector` | 连接器 | `ecosystem/connectors/cassie-venue-connector/` | `convert.py`（草稿→标准 venue）+ 样例 | **2 passed** | 产出可被 `backend/core/venue.load_venue` 直接加载；喂 Skill/Plugin | 备稿 |
| `cassie-demo-panel` | WorkSwarm 应用插件（application plugin） | `ecosystem/workswarm-app/cassie-demo-panel/` | extension.yaml + extension.py + frontend/dist（scaffold 生成后定制） | 结构校验 | WorkSwarm 侧栏内嵌本机 CASSIE；已装 `~/.jiuwenswarm/application_plugins/`（重启生效） | 备稿 + 本机已装 |
| issue / PR 草案 | 文档 | `ecosystem/openjiuwen_issue_draft.md` | 目标仓 AtomGit `openJiuwen/agent-core` | — | 资源表串号 + 非主线程 loop + ToolCard name ASCII | **未提交**（用户要求先只备稿） |

## 校验命令速查

```bash
# 官方校验（WorkSwarm 运行时）
workswarm.exe <workswarm-builtin>/references/capabilities/plugin-creator/scripts/validate_plugin.py \
  D:/CodeArtsAgent/agent/cassie-demo/ecosystem/plugins/cassie-emergency-toolkit
workswarm.exe <workswarm-builtin>/references/capabilities/agent-creator/scripts/validate_template.py \
  D:/CodeArtsAgent/agent/cassie-demo/ecosystem/experts/cassie-evacuation-expert
# 专家团（宿主版本受限时仅本地结构校验）
workswarm.exe <agent-group-creator>/scripts/register_group.py \
  D:/CodeArtsAgent/agent/cassie-demo/ecosystem/agent-groups/cassie-emergency-command-team --validate-only

# 自测
cd backend && .venv/Scripts/python.exe -m pytest -q                       # 主回归 37 passed, 1 skipped
cd ecosystem/skills/cassie-evacuation-router && python -m pytest tests/test_skill.py -q   # 3 passed
cd ecosystem/agent-groups/cassie-emergency-command-team && python -m pytest tests/test_team.py -q  # 3 passed
cd ecosystem/plugins/cassie-emergency-toolkit && python -m pytest tests/test_toolkit.py -q # 4 passed
cd ecosystem/connectors/cassie-venue-connector && python -m pytest tests/test_connector.py -q # 2 passed
```

## 本机 WorkSwarm 已安装（2026-12-16 按宿主真实 API 安装，重启生效）

| 资产 | 安装位置 | 状态 |
| --- | --- | --- |
| `cassie-demo-panel` | `~/.jiuwenswarm/application_plugins/cassie-demo-panel/` | 已装；宿主 SDK 验证 register/contributions/WS 方法通过 |
| `cassie-emergency-toolkit` | `~/.jiuwenswarm/agent/workspace/plugins/plugin_packages/local/cassie-emergency-toolkit/` | 已装；marketplace `installed=true`；`load_plugin_package` 解析 tools=7 |
| `cassie-evacuation-expert` | `~/.jiuwenswarm/agent/workspace/plugins/agent_templates/local/cassie-evacuation-expert/` | 已装（`import_agent_template` 成功） |
| `cassie-emergency-command-team` | `~/.jiuwenswarm/.agent_teams/agent_groups/local/cassie-emergency-command-team/` | 已装（`import_agent_group` 成功，19 角色） |
