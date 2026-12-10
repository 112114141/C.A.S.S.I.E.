# C.A.S.S.I.E. — 决策记录（docs/decisions.md）

> 记录开工确认要点、用户逐项确认的计划微调、以及开发中的关键决策。遵循交接书 14.0.5。

## 0. 开工确认（2026-12-08）
- 项目：C.A.S.S.I.E.（突发事件智能疏散中央自主决策服务系统），多 Agent 应急疏散中枢。
- 场景：**应急管理大学致远楼**整栋（约 10 几层，图纸后续逐层提供；当前按可配置 N 层简化立体占位）。
- 尺寸：暂缺，**标准门宽 0.9m 标定**兜底。
- 灾种：**火灾 + 踩踏风险 = P0**；**毒气/爆炸/化学泄漏 = P1 事件模板**（复用真实算法 + 简化扩散/爆炸模型 + 先查安全资料定参数，时间紧优先裁剪）。
- Agent 落地：**核心子集**（ReActAgent 承载 CDM + WorkflowAgent 编排 + 工具链 + **Cluster 细分** 感知/评估/规划）；19 Agent 蓝图仅在架构图/答辩保留。
- 演示重点：场景 A 低风险 + 场景 B 高风险，均衡。
- 演示环境：本机 Docker Desktop 一键；LLM=**DeepSeek**（API Key 待最终测试阶段配置，开发期 `--no-llm` 降级）。
- 优先级偏好：**更贴平台特性**（以保 P0 / 生态 40 为底线）。
- 交付：2026-12-15 内部交付 / 12-27 官方截止；团队分工按交接书 3.4。

## 1. 计划微调（用户逐项确认结果）
| 编号 | 内容 | 用户结论 |
|---|---|---|
| 微调1 | SwarmSkill `cassie-emergency-swarm` 用 SwarmFlow 生成可执行 `scripts/workflow.py` 并过 validator | 同意 |
| 微调2 | 高风险确认在 SwarmSkill 文档/答辩层映射为 SwarmFlow HITL、讲 HITS；运行时仍用自研 ConfirmDialog | 同意（仅文档/答辩层，如实标注边界） |
| 微调3 | CDM 内部 感知/评估/规划 用 JiuwenSwarm Cluster 模式细分 | 同意（若与独立 FastAPI+openjiuwen 栈冲突须先找用户确认） |
| 微调4 | Skill `cassie-evacuation-router` 按平台规范封装 + Skill Hub + GitHub 源码双通道 | 同意 |
| 微调5 | Skill 自演进仅文档/答辩层如实对齐；运行时保留参数级自演进 | 同意（仅文档对齐） |

## 2. 账号与仓库
- GitHub：账号 `112114141`；私有库 **`C.A.S.S.I.E.`** = https://github.com/112114141/C.A.S.S.I.E.
- Git 提交身份：左晟宇 / 18845329616@163.com
- AtomGit：`z112114141`（已绑定 GitHub，收尾阶段做镜像）
- openJiuwen Agentic Hub / Swarm Skills Hub：`https://swarmskills.openjiuwen.com/`（用 GitHub 登录）
- issue/PR：`openJiuwen-ai/agent-core`（GitHub）

## 3. 待补（不阻塞 Day1）
- 图纸（放入 `floorplans/` 后按 5.4.1 解析）。
- DeepSeek API Key / Base / 模型名（最终测试阶段）。

## 4. 楼层范围与图纸范围（2026-12-10 用户确认，14:19 更正为 12 层）
- **总楼层数 = 12 层。**
- **1–4 层：精建**（用户提供每层 1 张 PNG/JPG 平面图与详细信息，按 5.4.1 管道解析）。
- **5–12 层：简化占位**，构造近似 4 层；3D 与 UI 标注「简化层」，仍整栋立体、可切换。
- **图纸不含尺寸** → 按**标准门宽 0.9m** 标定兜底（已锁定）。
- 文档（`docs/architecture.md`/`technical_solution.md`）与演示视频中**必须写明"仅 1–4 层为详细建模，5–12 层为简化占位"**，不得表述为全楼层精建。
- 场景 `venue_school.json` 已按 12 层重建：1–4 层 `detail_level=pending_detail`（待图纸精建），5–12 层 `simplified=true`。图纸到位后替换 1–4 层并将 4 层简化结构克隆到 5–12 层。
- 图纸交付方式：用户提供**一个含 1–4 层平面图的文件**，由 AI 裁切为 `1F.png`–`4F.png` 放入 `floorplans/`。

## 5. Day3 场景精建口径（2026-12-10 用户上传《致远楼全楼层信息汇总.docx》后确认）
- **已收到** 4 张墙上「安全疏散示意图」翻拍照片（image1–4 = 1F–4F），已裁切落盘；识别细节见 `docs/floorplan_extraction.md`。
- **尺寸口径**（以 Word 为准）：占地约 2125 m² → 建模 62.5m × 34.0m；建筑高度约 45 m → 层高 3.75 m；门洞 0.9m/90 人·min⁻¹；走廊 2.4m/150；楼梯 1.8m/100、单层行走 7 m。
- **12 层策略（用户选 A）**：1–4 层 `detailed`（图纸+Word）；5–10 层 `same_as_4f`（Word「四层到十层布置相同」）；11–12 层 `simplified`（4 层构造克隆 + 按 Word 房间清单替换，UI/文档标注简化层）。
- **1F 出口**：按 Word 第五部分共 13 个门洞，建模分 4 组：北门 480（6 门）、大厅正门 400（5 门）、东门 80、南门 80；各层另有中/西/东 3 部楼梯竖向连通。
- **演示场景（已写入 `/api/demo/examples`）**：
  - A 低风险：1F 会议室 (53, 9)，severity 0.35 / speed 0.2，影响 1–2 层 → 初始 max_util 2.08 → 主方案 **0.88**。
  - B 高风险：2F 现代管理实验中心机房 (20, 9)，severity 0.85 / speed 0.7 / crowd 1.4，影响 2–3 层 → 初始 1.49 → 主方案 **0.94**（仍近饱和）→ 备选2 **0.60**；火场核心 2 间房不可达属预期，界面按「火场封锁」提示。
- **算法修正（保持规格 6.3 ≤10 轮 / 每轮 1 区域的骨架）**：迭代转移目标从「固定最低利用率出口」改为在所有**可达且利用率更低**的出口中取 **(时间增量, 目标利用率)** 字典序最小；修复“最低出口被火封锁时整轮放弃”“等增量时来回搬同一区域、空出口永远轮不到”两个缺陷。
- **接口扩展**：`/api/algo/routes`、`/api/algo/plans` 新增可选 `floors`（受影响楼层）；缺省 None = 整栋，向后兼容。物理含义：火灾时仅疏散受影响楼层，其余楼层暂避。
- **待核对项**：3F 图上「合三/合四」vs Word「合五/合六」（已按 Word）；4F Word 南侧漏写 20404（已按图纸补）；1F Word「第十一阶梯教室」vs 图上 OCR「第七阶梯教室」（已按 Word）；房间边界受翻拍透视影响约 ±1–2%。

## 6. Day4 事件链路决策（2026-12-10）
- **事件接口落地**：`POST /api/events`（线程内异步编排，立即返回 event_id）、`GET /{id}/stream`（SSE，`follow=0` 可只回放）、`GET /{id}`、`POST /{id}/confirm`、`GET /{id}/logs`、`GET /api/history`、`GET /api/status`；`POST /api/drills` 留到 Day5（对应规格 7.5）。
- **编排阶段**：感知 → 威胁 → 路线 → 分流 → 分级 → 分支（high: 阻塞等确认；low/medium: 自动下发）→ 广播 → 记忆。高风险确认超时 300s 置 `expired`，不广播。
- **DSM 四层**：SQLite `raw_logs / event_summaries / structured_decisions / venue_profiles` + `audit`；**先落库再置 `dispatched`**，保证 `/api/history` 与第二次事件的“历史参照”不丢失。DB 文件 `backend/app/data/cassie_memory.db`，`*.db` 已忽略。
- **分流算法修正（区域组转移）**：原“每轮只搬 1 个区域”在 1F 823 人压 80 人·min⁻¹ 南门时 10 轮后 util 仍 2.16；按规格 6.3 原文“区域**组**转移”改为每轮批量搬（同轮每区域只搬一次、目标出口按 0.9×容量×时长封顶），≤10 轮收敛：A 场景 2.16 → **0.83**，B 场景 1.49 → **0.81**。420 人 4 出口用例仍 <0.9（0.787）。
- **“最近出口”口径**：本层有 `exit` 节点（1F 的门）按门算；上层无 `exit` 则按本层楼梯口算（Word：各层安全出口 3 个=中间与两边楼梯）。否则 1F 把楼梯也计入，任何位置都在 15m 内，规格要求的“低风险自动下发”无法演示。
- **场景 A 点位调整**：原 1F 会议室 (53,9) 距最近门 12.4m，被 6.4 规则判 high（必须人工确认），与“A 低风险、B 高风险”的演示设计冲突；改为 **1F 合教二 (34,14)**（距最近门 16.6m → low，自动下发）。B 保持 2F 机房 (20,9)（距楼梯 14.0m → high）。§5 中 A 的旧点位与 0.88 数值以本节为准。
- **前端**：本日只做后端链路；AgentTrace / ConfirmDialog / 广播面板与 3D 路线/热力可视化放到 Day4 之后的前端日。

## 7. Day5 前端事件链路 + 配置隔离决策（2026-12-10）
- **LLM 接入（本地网关）**：`API_BASE=http://127.0.0.1:8330/v1`、`MODEL_NAME=deepseek-v4.1-flash-1017`，Key 只写 `backend/.env`（已 gitignore），不进仓库、不进 `.env.example`。实测 `/chat/completions` 可通（prompt 35 / completion 20 tokens）。因该网关仅本机可达，`.env.example` 仍保留公网 DeepSeek 示例并注明“换机器改回 `NO_LLM=true`”。
- **配置被宿主环境变量污染（已修）**：本机系统环境存在 `MODEL_NAME=openpangu-2.0-pro`、`API_BASE=https://example.com/...`，pydantic 无前缀读取时静默覆盖项目 `.env`，`/api/health` 报出错误模型名。改为 `config.py` **只从 `backend/.env` 取值**，外部覆盖必须显式写 `CASSIE_*`；`/api/health` 增加 `llm_model` 与 `ui` 字段便于自证。
- **单端口托管**：`frontend/dist` 存在时由 FastAPI `StaticFiles(html=True)` 挂在 `/`，界面与接口同源，演示只需 `uvicorn app.main:app --port 8000` + 浏览器打开 `http://127.0.0.1:8000/`；`dist` 不存在时 `/` 回落到 `/docs`。Vite dev（5173）保留给开发期热更新。
- **前端结构**：`api.ts` 增事件/SSE/状态/历史类型与客户端；`AgentTrace.tsx` 渲染 9 步轨迹（agent 色、工具名、生态组件徽章、观察截断）；`ConfirmDialog.tsx` 展示三方案对比（最大出口利用率 + 预计疏散）、操作人、理由、驳回/采用所选/确认下发；`App.tsx` 增场景 A/B 按钮、风险卡、方案卡、广播卡（含 `speechSynthesis` 中文播报）、决策解释、历史参照、状态灯（standby/awake/emergency/recovering）。
- **确认弹窗不出现的根因（已修）**：原实现“仅在 `state==='awaiting_confirm'` 时轮询详情”，而详情第一次拉取时事件还在 `running`，形成死锁，弹窗永远不渲染。改为**事件运行中（running）也轮询**（1.2s），待确认期间 1.5s；实测 6 步后弹窗正常出现。
- **步骤号跳号（已修）**：`_emit` 原用调用方传入的固定 step，低风险分支跳过确认导致轨迹缺 `#7`。改为按实际产出顺序 `len(steps)+1` 自增，轨迹恒为连续 1..9。
- **确认时选备选方案**：原 `approve` 分支忽略 `plan_id`，用户选 alt1/alt2 后点“确认下发”仍按主方案广播。改为 approve/choose_alt **都尊重 `plan_id`**：选 alt1/alt2 时按该方案重算广播、`decision.plan_id` 记录实际采用方案（实测 `plan_id=alt2` → 广播出口顺序变为东门优先）。
- **待确认期间暴露中间结果**：事件在 `awaiting_confirm` 时 `GET /api/events/{id}` 返回 `threat/plans/risk`（此前只在 dispatched 后返回，前端弹窗无方案可对比）。
- **截止口径调整（用户 12-10 指示）**：全部工作含缓冲与彩排须在 **2026-12-18** 前完成，原“12-15 内部交付 / 12-27 截止”按此压缩。
- **资料参考**：新增 `docs/references.md`，已核对 GB 50016-2014(2018) 5.5 节条款（门 ≥0.90m、走道/楼梯 ≥1.10m、相邻出口 ≥5m、教学建筑 75m² 单门、疏散距离表、百人净宽指标）；事故案例与疏散速度/流量取值范围因检索额度耗尽标为「待核实」，未核实前不对外引用。
