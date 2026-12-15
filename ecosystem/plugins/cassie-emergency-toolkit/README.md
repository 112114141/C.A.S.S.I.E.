# CASSIE 应急工具包（cassie-emergency-toolkit）

> 类型：Plugin / 工具包（package_type=plugin）｜ 7 个 Tool（6 算法 + 1 连接器）
> 来源：把 CASSIE DEMO `backend/app/agents/tools.py` 的内联工具封装成**可加载插件**；算法复用 `backend/app/core`，与 DEMO 数值同源。

## 1. 用途

给任意 Agent（或 JiuwenSwarm 插件加载器）提供一套可直接调用的疏散算法工具：
读场所 → 威胁评估 → 路线规划 → 防踩踏分流 → 风险分级 → 广播文案，外加一个 venue 结构连接器。

## 2. 工具清单（manifest.tools）

| Tool（class） | 作用 | 输入（必填） |
| --- | --- | --- |
| `read_venue`（ReadVenueTool） | 读场所：楼层/区域/在楼人数/出口容量 | 可选 `floors`、`venue_path` |
| `assess_threat`（AssessThreatTool） | 危险半径 R、受影响节点、暴露人数 | `floor,x,y`（可选 `severity` 等） |
| `plan_routes`（PlanRoutesTool） | 多源 Dijkstra 路线 | `floor,x,y` |
| `optimize_flow`（OptimizeFlowTool） | min-max 分流三方案与利用率 | `floor,x,y` |
| `grade_risk`（GradeRiskTool） | 风险等级、置信度、触发规则 | `floor,x,y` |
| `draft_broadcast`（DraftBroadcastTool） | 中文广播文案（可选 `plan_id`） | `floor,x,y` |
| `venue_connector`（VenueConnectorTool） | 校验建筑 JSON 是否符合 venue 结构 | `venue` |

## 3. 怎么用

```bash
# 无 LLM 串联跑一遍（7 个工具）
python examples/run_toolkit.py --pretty

# 自测
python -m pytest tests/test_toolkit.py -q
```

在 JiuwenSwarm 中：插件安装后，在扩展里看到「CASSIE 应急工具包」，新对话输入区勾选该插件 chip 即可触发（推荐提问见 `manifest.quick_inputs`）。

## 4. 规范说明（对照 plugin-creator 规范）

- `manifest.json`：`package_type=plugin`、`id` 与目录名一致、`default_init_input` 与 `quick_inputs[0]` 一致、`tags/quick_inputs` 各 3 条；
- `tools[]` 每项含 `file/class/display_name/display_description`，类名 PascalCase 与文件一致；
- 工具类继承 `openjiuwen.core.foundation.tool.Tool`，无参构造 + `ToolCard(id, name, description, input_params)`，`input_params` 为合法 JSON Schema（`type:"object"`）；
- `invoke` 捕获异常返回 `{"success": false, "error": ...}`，不抛裸异常。

## 5. 用在项目里（集成点）

1. **独立可用**：`examples/run_toolkit.py` 无 Web/LLM 跑通 7 工具；
2. **与 DEMO 同源**：数值与 `cassie-evacuation-router` Skill、`POST /api/events` 一致（`tests/test_toolkit.py` 断言到 1e-9）；
3. **可被加载**：按 JiuwenSwarm plugin 规范放置到 `plugin_packages/local/` 后由插件系统加载（当前按团队要求仅仓库备稿，不写本地目录、不发布 Hub）。

## 6. 限制

- 算法为工程近似（Dijkstra + min-max + 经验时间），非 CFD/社会力仿真；
- `venue_connector` 只做结构校验与计数，不做字段级单位换算；
- 工具不含 LLM 调用（文案为规则模板）。
