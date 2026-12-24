# CASSIE 生态资产登记表（备稿）

> 团队：四校联盟CASSIE ｜ 更新：2026-12-15 ｜ 状态：**仓库 + 提交包内备稿，未发布 Hub**
> 所有资产复用 `backend/app/core` 同一套算法，与 DEMO 数值同源；发布状态如实标注。

| 资产 | 类型 | 仓库路径 | 规范 / 官方校验 | 自测 | 用在项目里 | 发布状态 |
| --- | --- | --- | --- | --- | --- | --- |
| `cassie-evacuation-router` | Skill | `ecosystem/skills/cassie-evacuation-router/` | SKILL.md + CLI `skill.py` | **3 passed** | 独立分流算法 CLI；被专家团/工具包以同一口径对照 | 备稿（未发 Hub） |
| `cassie-emergency-swarm` | SwarmSkill | `ecosystem/swarm-skill/cassie-emergency-swarm/` | SKILL.md + workflow.md + example_run.md | 文档完整 | 多 Agent 协作协议；与 orchestrator 11 步流水线对应 | 备稿 |
| `cassie-emergency-command-team` | 专家团 agent_group | `ecosystem/agent-groups/cassie-emergency-command-team/` | 按 `agent-group-creator` package-spec（19 角色：CDM7/DSM4/PAS5/SMH3）；**官方 `register_group.py` 因宿主 WorkSwarm 缺 `jiuwenswarm.agents.swarm.agent_group` 未能执行**，仅本地结构校验 | **3 passed** | `run_team.py` 无 LLM 跑核心子集；19 角色 ↔ 运行时映射表 | 备稿 |
| `cassie-emergency-toolkit` | 插件 plugin（7 Tool） | `ecosystem/plugins/cassie-emergency-toolkit/` | 官方 `validate_plugin.py`：**L0/L1/L2 全 PASS（7 tools 热加载）** | **4 passed** | `examples/run_toolkit.py` 串联；算法与 core/Skill 一致 | 备稿 |
| `cassie-evacuation-expert` | 专家 agent_template | `ecosystem/experts/cassie-evacuation-expert/` | 官方 `validate_template.py`：**L0/L1/L2 全 PASS** | 校验通过 | 研判 persona（威胁评估/分级/GB 50016）；可被专家团复用 | 备稿 |
| `cassie-venue-connector` | 连接器 | `ecosystem/connectors/cassie-venue-connector/` | `convert.py`（草稿→标准 venue）+ 样例 | **2 passed** | 产出可被 `backend/core/venue.load_venue` 直接加载；喂 Skill/Plugin | 备稿 |
| `cassie-app` | WorkSwarm 应用（标准应用形态） | `ecosystem/workswarm-app/cassie-app/` | 内置 `web/`（预构建前端，直接托管）+ `app_server.py`（**启动自动拉起本机后端** + `/api` 同源代理 + `/_workswarm/status\|shutdown`）+ `assets/app-icon.png` | 端到端：应用起后自动起 backend，`/` 200、`/api/health` 200（tools=10） | 从应用市场启动 CASSIE 决策台；已本机登记 app_id=local-5249ea7557920c1566db1d7c | 已登记 + 已联调（自托管+自启后端） |
| issue / PR | 文档 | `ecosystem/ecosystem_report.md §2.2`、`ecosystem/openjiuwen_issue_draft.md` | openJiuwen agent-core / agent-gateway / jiuwenswarm | — | agent-core #4005/#4006（强相关） + 宿主 4 条（环境相关） | **已提交，均 OPEN 待审核**（未合并） |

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
cd backend && .venv/Scripts/python.exe -m pytest -q                       # 主回归 57 passed, 1 skipped
cd ecosystem/skills/cassie-evacuation-router && python -m pytest tests/test_skill.py -q   # 3 passed
cd ecosystem/agent-groups/cassie-emergency-command-team && python -m pytest tests/test_team.py -q  # 3 passed
cd ecosystem/plugins/cassie-emergency-toolkit && python -m pytest tests/test_toolkit.py -q # 4 passed
cd ecosystem/connectors/cassie-venue-connector && python -m pytest tests/test_connector.py -q # 2 passed
```

## 本机 WorkSwarm 已安装（2026-12-16 按宿主真实 API 安装，重启生效）

| 资产 | 安装位置 | 状态 |
| --- | --- | --- |
| `cassie-app` | 应用市场登记 `app_id=local-5249ea7557920c1566db1d7c`（v1.0.1） | 已登记；内置前端 web/ + 启动自动拉起本机后端，已端到端验证 `/api/health` 200 |
| `cassie-emergency-toolkit` | `~/.jiuwenswarm/agent/workspace/plugins/plugin_packages/local/cassie-emergency-toolkit/` | 已装；marketplace `installed=true`；`load_plugin_package` 解析 tools=7 |
| `cassie-evacuation-expert` | `~/.jiuwenswarm/agent/workspace/plugins/agent_templates/local/cassie-evacuation-expert/` | 已装（`import_agent_template` 成功） |
| `cassie-emergency-command-team` | `~/.jiuwenswarm/.agent_teams/agent_groups/local/cassie-emergency-command-team/` | 已装（`import_agent_group` 成功，19 角色） |

## 自包含化与分发（2026-12-16）

**自包含化**：Skill `cassie-evacuation-router`、插件 `cassie-emergency-toolkit`、专家团 `cassie-emergency-command-team`
内嵌 `_core/`（venue/graph/threat_model/split_flow/risk_rules/pipeline）与 `data/venue_school.json`；
运行脚本优先用内嵌 core，找不到才回退仓库 `backend`。已用**系统 Python（无仓库 backend）**独立跑通，
数值与 DEMO 全精度一致（A 0.65414 / B 0.81644）。重新生成：`python scripts/embed_core.py`。

**本机 Skill 安装**（`~/.jiuwenswarm/agent/workspace/skills/`，重启 WorkSwarm 或新会话后可直接调用）：
- `cassie-evacuation-router/`（SKILL.md + skill.py + `_core` + data + tests）
- `cassie-emergency-swarm/`（SKILL.md + workflow.md + example_run.md）

**分发包（本机打包，未发布 Hub）**：`python scripts/pack_assets.py` → `../_dist_assets/`：

| zip | 源文件数 | 大小 | 解压冒烟 |
| --- | --- | --- | --- |
| `cassie-evacuation-router.zip` | 13 | 42 KB | skill main=0.65414 risk=low（含 LICENSE/NOTICE/THIRD_PARTY/INSTALL） |
| `cassie-emergency-swarm.zip` | 4 | 14 KB | 文档型（含许可文件） |
| `cassie-emergency-toolkit.zip` | 20 | 51 KB | `load_plugin_package` OK（7 tools；含许可文件） |
| `cassie-evacuation-expert.zip` | 4 | 12 KB | manifest/persona ok（含许可文件） |
| `cassie-emergency-command-team.zip` | 52 | 65 KB | run_team 跑通，19 角色（含许可文件） |
| `cassie-app.zip` | 12 | 350 KB | 标准应用（内置 web 前端 + app_server 自启后端 + 图标；含许可文件） |
| `floorplan-to-building-model.zip` | 9 | 17 KB | 模板生成/校验脚本 + 图标 ok（含许可文件） |

每个 zip 内含 `INSTALL.md`；汇总见 `_dist_assets/MANIFEST.md`。

## 2026-12-17 更新

- **7 个分发包 zip 均含 `LICENSE`（Apache-2.0）/`NOTICE`/`THIRD_PARTY.md` + `INSTALL.md`**；已重打包并全部冒烟通过
  （router main=0.65414 / toolkit 7 tools / team 19 角色 / expert / swarm / app / floorplan 均 ok）。
- 新增 Skill **`floorplan-to-building-model`**：平面图 → 结构化 `venue.json` + 3D 楼体预览
  （`gen_venue_template.py` / `validate_venue.py` / `render_preview.html`）；可装本机 skills/ 直接调用，
  源码见 `ecosystem/skills/floorplan-to-building-model/`。
- **应用升级为自托管 + 自启后端**：内置预构建前端 `web/`（应用直接托管，不再 iframe 壳子），`app_server.py` 启动时
  自动发现仓库 `backend/` 并拉起 `uvicorn app.main:app`，`/api` 同源代理；已端到端验证应用起来后 `/api/health` 返回 200。
  本机应用市场登记 `app_id=local-5249ea7557920c1566db1d7c`（v1.0.1）；旧的 application plugin（`cassie-demo-panel`）已停用移除。
