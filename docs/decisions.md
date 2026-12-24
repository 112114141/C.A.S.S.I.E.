# C.A.S.S.I.E. — 决策记录（docs/decisions.md）

> 记录开工确认要点、用户逐项确认的计划微调、以及开发中的关键决策。遵循交接书 14.0.5。

> **口径提示**：本文为按日期的决策日志，早期条目中的数字为当时状态（如人数曾记 4673、场景 A 主方案曾 0.684、pytest 曾 34/52 passed、视频曾 2:08、轨迹曾 9 步、工具卡曾 9 项）。**当前权威口径以 `docs/reference_numbers.md` 为准（人数 4771、A 主方案 0.654、pytest 57 passed、视频 4:32）**。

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

## 8. 12-10 晚 UI 全流程自测（真实浏览器操作）与三处修复
- **自测方式**：不再依赖会返回缓存的浏览器子代理，改用 **CDP 直连**托管 Chrome（9333），脚本按真实用户路径点击按钮、读 DOM、量画布、截屏测亮度；共 17 项断言，全部 PASS。
- **修复 1（关键，黑屏根因）**：3D 画布被 r3f 用**默认 300×150** 渲染——`Canvas` 在 `visibility:hidden` 的图层里挂载/重挂载时，容器测量为 0，之后 ResizeObserver 未再触发，画面只剩 CSS 背景渐变（这就是“切 2D 再回来就黑”的真相）。修法：`Building3D` 外层加 `.scene3d-host`（绝对定位撑满）+ 显式 `style={{width:'100%',height:'100%'}}`，并在挂载/切视图/换楼层时主动 `dispatchEvent(new Event('resize'))`（60/240/800ms）+ `onCreated` 再踢一次。实测画布 1040×379（buffer 1872×682），**场景区平均亮度 9.7 → 60.7**，VQA 复核“楼板/房间色块/楼梯井/发光路径/出口光柱/起火点波纹均可见，无大面积黑区”。
- **修复 2（确认按钮误触 409）**：弹窗为稳定而常挂载 + CSS 隐藏，隐藏态的“确认下发”仍可被程序化点击命中，此时后端仍是 `running` → `409 event state is running`。修法：`ConfirmDialog` 的按钮 `disabled={busy || !open}`；`App.onConfirm` 遇 409 自动等待 700ms 重试一次（演示时手快/回车也不至于失败）。
- **修复 3（入参校验）**：`POST /api/events` 增加校验——未知 `venue_id` → 404；未知灾种 / 楼层越界 / 坐标越界 → 400，避免脏事件污染历史与 DSM。实测 400/400/404/400 均符合预期。
- **实测通过的检查项**：首屏（品牌/12 楼层/三个视图按钮/轨迹空态）｜场景 A（8-9 步连续轨迹、危险半径、三方案 0.68/2.07/0.46、广播文案、决策解释、历史参照、自动下发无弹窗、无错误卡片）｜场景 B（弹窗可见、方案数值齐全、填理由、确认下发、弹窗关闭、广播出现、状态灯 emergency→recovering）｜驳回路径（弹窗关闭，事件终态 `rejected`）｜视图切换（2D SVG 渲染、3D 单层聚焦/分层展开往返后画布尺寸保持 1040×379、WebGL `gl-ok`）｜2D 叠加层（95 条路径 / 31 条虚线 / 3 部楼梯 / 出口百分比 45%、68%）｜楼层切换（11F 显示“简化层”、房间 16）｜语音开关（开↔关）｜控制台零报错。
- **未覆盖/已知边界**：语音播报只验证了开关与文案，未验证实际发声（依赖系统 TTS 音色）；移动端窄屏布局未测；历史参照里出现的 0.68/0.86 是重启后新参数档位的记录，属正常波动。

## 8. Day5b 可视化重做（2026-12-10 用户反馈“点 2D 平面黑屏、还是不好看”）
- **“黑屏”定性：不是崩溃，是整体过暗**。像素采样证据（改造前）：3D 区域平均亮度 **9.7/255**（1F）、9.9（2F）、10.9（4F）、15.7（12F），WebGL `isContextLost=false`、`getError=0`、控制台零 error。2D 视图同样是深底（#0d1728）叠 22% 透明色块，视觉上等同黑屏。**根因：材质不发光 + 环境光 0.8 + 深色背景 + 房间不透明度低**，与楼层切换无因果关系（切 2F/4F/12F 均能渲染）。
- **改造方向（参考来源）**：①`gisfinder/blueprint3d-1`（three.js 做 2D 平面 → 3D 室内设计，可参考其平面/立体双视图与相机组织）；②three.js 官方与中文站示例（网格地板、雾效增强纵深、OrbitControls）；③国内“智慧楼宇/建筑可视化监控”大屏文章的视觉要素——**楼层热力、扩散波特效、路径动画、多文本渲染、下钻**。结论：不换技术栈，仍用 R3F，只把视觉“大屏化”。
- **3D 改造**：径向渐变背景（#17324f→#080f1b）+ 环境光 1.15 / 主平行光 1.35 / 副光 0.5 / 半球光 0.75；房间块 `emissiveIntensity` 0.5（走廊 0.16）+ `toneMapped=false`，另加白色轮廓线；疏散路径改“发光管 + 加法混合光晕 + 呼吸闪动”；起火点加向外扩散波纹环；出口改发光柱 + 环形光晕 + Html 标签（名称/利用率）；楼梯改为竖向井道；房间名用 drei `<Html>` 贴标签（仅当前层、面积达阈值）；房间几何与轮廓用 `useMemo` 缓存，避免切层反复创建 GPU 资源。
- **2D 改造**：整体改**浅色蓝图**主题（背景 #f7fafd、房间粉彩填充 + 类型色描边、深色文字），疏散路径“白描边 + 流动虚线”（CSS `stroke-dashoffset` 动画），出口按利用率着色并标百分比，楼梯斜线填充，起火点脉动，补标题栏（楼层/尺寸/房间数）、10m 比例尺、指北针。**浅底深字 + 白描边是这次“看不清”的主要解法**。
- **兜底（评委机/远程桌面）**：新增 `SceneBoundary` 错误边界（3D 抛错时提示并可一键切 2D）+ `webglAvailable()` 探测（无 WebGL 自动降级到 2D 平面）。避免演示现场因驱动/远程桌面直接黑屏。
- **验证边界（如实记录）**：本轮 `browser_agent` 对同一查询三次返回缓存旧结果（`browser_query_resume_not_allowed` / `task_deadline_exhausted`），未能取得改造后的截图与亮度复测；已完成的是：`npm run build` 通过、构建产物内已含新样式与标签类名（`tag3d-fire`/`plan2d-light`/`dashflow` 命中）。**改造后亮度复测待用户刷新页面确认**。

## 8. 图纸复核与几何重构（2026-12-10 晚，用户质疑“和那 4 张图一样吗”后）
- **触发**：此前 1–4F 几何是把 Word 房间清单按“北排/南排各一排”硬排，并未逐图核对，1F/2F/3F 与图不符。
- **核对方法**：4 张图逐张 `image_ocr` 取文字，再用视觉问答按「上带/中带/下带 + 西→东」核读顺序（3F 的 VQA 调用超时，改用其 OCR 结果交叉确认）。结论：**只有 4F 与图一致**。
- **查出的具体错项（旧 → 新）**：
  - 1F：北排应为「第六阶梯教室 | 北门 | 第七阶梯教室」，旧版把管理室/卫生间/监控室塞进北排、并用「第十一阶梯教室」（图上为第七）；报告厅、合教一/二 的所在带与图不符；图上「门卫值班室」旧版写成南排「保卫处值班室」；「玻璃门」按图补为房间但标注非出口。
  - 2F：休息廊、机房、管理系教研室所在带与图不符（图：机房与教研室在中带，休息廊/门廊在南带）。
  - 3F：图上南排是「合四 | 合三 | 多媒体管理室」，旧版写成合五/合六，并把文秘档案实验室/20305/休息廊/20302/20301（中带 5 间）塞进南排、多媒体管理室位置错。
  - 4F：名称、顺序、带位与图一致，保留。
- **重构方式**：生成器改为「房间带 / 走廊带交替」的数据驱动结构：1F/2F/3F 三条房间带（北排 / 中排 / 南排）+ 两条走廊，4F 两条房间带 + 一条走廊；门开向较近走廊；同层两条走廊用西/中/东三部楼梯竖向连通；跨层楼梯仍为 7m、1.8m、100 人/min；房间宽度按权重铺满（图上无尺寸，属近似）。
- **规模变化**：节点 445→495、边 466→522、区域 195→200、人数 4603→4673（1F 17 间、2F 14 间、3F 18 间、4F 16 间）。
- **演示点位随几何更新**：场景 A → 1F 合教二 **(8.75, 9.5)**；场景 B → 2F 现代管理实验中心机房 **(23.7, 19.0)**。
- **新几何实测**：A 初始最大出口利用率 1.038 → 主方案 **0.684**，风险 low（距最近出口 19.7m），自动下发；B 初始 0.99 → 主方案 **0.859**，风险 high（触发 `hazard_near_exit<15m`，距楼梯 9.0m），进入待确认，确认后 `dispatched`。`pytest` 34 passed。
- **仍属近似（文档/答辩须如实标注）**：房间宽度与进深按权重分配（图纸无尺寸）、卫生间/电梯按图文字拆分、5–10 层同构 4F、11–12 层简化；3D/2D 为拓扑示意，不是施工图复刻。§5 中「合五/合六」「第十一阶梯教室」按 Word 的写法已被本节取代（以图为准）。

## 8. 可视化重做（2026-12-10 用户反馈“3D 不清楚、上层挡下层、看不清人流路线”）
- **问题定位**：原实现把 12 层按真实层高等差堆叠、非当前层用 0.16 透明度整块渲染，上层墙/房间面叠在一起形成“毛玻璃幕”，既挡视线又糊住本层；且没有 2D 视图，路线/利用率无法直读。
- **三种视图（工具条切换）**：
  1. **3D 单层聚焦**（默认）：当前层做实心“建筑模型”——楼板 + 房间低矮楼块（0.34m）+ 墙体只画线条轮廓；其余楼层仅保留极淡轮廓并按 5.4m 额外间距上下分开，提供“整栋”空间感但不遮挡本层；相机按层重置。
  2. **3D 分层展开**：12 层按 5.6m 间距展开，当前层实色、其他层淡色，用于讲“整栋 + 当前层”。
  3. **2D 平面**：原生 SVG（`FloorPlan2D.tsx`），按图纸坐标绘制房间矩形与名称/人数、门洞、楼梯、出口利用率百分比、起火点（脉冲标记）、疏散路径（按出口着色 + 虚线，线宽随人数），右下角图例。
- **路线渲染改为原生 three**：不再用 drei `Line`（Line2）与 `Html` 浮层，改用**圆柱段**沿路径绘制（半径 0.14–0.5m 随人数），既能控粗细，也去掉两个可疑的运行时依赖；出口利用率改用柱体颜色 + HTML 图例表达（3D/2D 共用一套图例）。
- **方案联动**：工具条新增“主方案/备选1/备选2”切换（带各自最大利用率），3D 与 2D 同步按所选方案画路线；起火点取自事件输入坐标。
- **已知待验证**：本机无法直接看图，控制台曾捕获一条 `Uncaught`（message 为空，疑为 R3F/ResizeObserver 类无害告警），已移除 Html/Line 依赖待复测；视觉效果需人工确认。

## 9. Day6：openjiuwen 真接入（2026-12-11）

- **三级引擎**（`backend/app/agents/engine.py`）：ReActAgent（真 LLM 自主编排）→ WorkflowAgent（确定性编排）→ 纯规则兜底。
  前两级的所有步骤先写进 `buffer`，**只有整级成功才 flush**，失败立刻丢弃脏轨迹；成功但少调工具时由编排层补算，
  轨迹里如实标「（补算）· openjiuwen WorkflowAgent」，不假装是模型调用。
- **工具层**（`agents/tools.py`）：9 个 ToolCard = 6 个算法工具（read_venue / assess_threat / plan_routes /
  optimize_flow / grade_risk / draft_broadcast）+ 3 个分支骨架（branch_decision / auto_dispatch / await_confirm）。
  **ToolCard 的 name 必须是 ASCII**（网关校验只允许 `a-zA-Z0-9_-`，中文名会让模型调用 502），中文写在 description。
- **事件循环**（`agents/runtime.py`）：事件线程不是主线程，`asyncio.run` 会报
  `There is no current event loop in thread 'Thread-1'`；改为一个常驻 daemon loop + `run_coroutine_threadsafe`。
  `Workflow` 对象也必须在 loop 线程内构造（内部取当前 loop）。
- **Workflow 构图**（`agents/flow.py`）：自定义节点必须继承 `WorkflowComponent`（只继承 `ComponentExecutable` 会报
  `'Stage' object has no attribute 'add_component'`）；`End` 的 `inputs_schema` 引用要写 `${node_id.key}`；
  `WorkflowAgent` 用 `agent.add_workflows([flow])` 传实例，`flow.card` 是属性不是方法。
- **全局资源表冲突（本轮实际踩到的坑）**：`Runner.resource_mgr` 是进程级单例。第二次事件复用同名 workflow id 会命中
  上一次注册的旧图（旧 `DecisionRun` 闭包），轨迹写进已结束的事件、新事件只剩 3 步；同名工具也会把调用打到旧 run。
  处理：workflow/agent id 每次加随机后缀、跑完 `remove_workflow`/`remove_agent` 释放；工具注册用
  `add_tool(t, refresh=True)` 覆盖为本次闭包。
- **演练自演进**（`core/drills.py` + `api/drills.py`）：3 轮人流（×1.0 / ×1.25 / ×1.5）各跑一遍完整算法，
  某轮最大出口利用率超预警线就演进分流参数，第 4 遍复跑对比，**无改善即回滚**（`kept=false` 记原因）。
  数值口径与规格差异：规格写「容量系数 −5%」，但容量下降必然抬高利用率、与「演进后数值下降」的验收相矛盾，
  DEMO 改为 **+5%（增开应急通道）+ 其他出口权重 +1**，并在 `note` 里写明；预警线取 0.85、红线 0.9
  （min-max 优化把最大利用率稳定压在 ≤0.9，规格的「>0.9 触发」在正常人流下几乎不可达）。
- **测试口径**：`tests/conftest.py` 强制 `CASSIE_NO_LLM=true`，默认 34 passed + 1 skipped，可重复、不依赖本机网关；
  真实 ReAct 链路用 `CASSIE_LIVE_LLM=1 pytest tests/test_react_live.py` 单独跑（实测 78s 通过，工具调用 6 / 模型调用 7）。
- **前端**：轨迹每步显示生态组件徽章（ReActAgent 蓝 / WorkflowAgent 青 / HITL 分支灰 / 补算黄），事件卡片显示
  「引擎 react · 工具调用 6 · 模型调用 7」；决策面板新增「演练模式 · 自演进」卡片（演进前后柱状对比 + 3 轮明细 +
  演进日志 + 回滚原因）。

## 10. Day8：Docker 化与部署形态（2026-12-11）

1. **单镜像承载前后端**：`backend/Dockerfile` 多阶段构建（node:22 构建 dist → python:3.12-slim 运行），
   容器内布局 `/repo/backend` + `/repo/frontend/dist`，与 `main.py` 中 `parents[2]/frontend/dist` 一致。
   对外只暴露 8000 一个端口，评委 `docker compose up -d` 一条命令即可打开页面。
2. **数据与镜像分离**：`CASSIE_DB_PATH=/data/cassie_memory.db` + `cassie_data` 卷；
   `memory.py` 首次启动 `mkdir(parents=True)`，避免卷遮蔽镜像内 `venue_school.json`。
   注意卷只挂 `/data`，不挂 `/repo/backend/app/data`，否则会盖掉场所数据。
3. **前端改为同源相对路径**（重要）：`api.ts` 的 `BASE` 由 `http://localhost:8000` 改为 `''`，
   dev 由 `vite.config.ts` 的 `/api` proxy 转发。
   原因：容器内 `.env` 不随镜像分发，`cors_origins` 回落到默认白名单（只含 5173），
   而页面在 `127.0.0.1:8000` 请求 `http://localhost:8000` 属跨源 → 浏览器拦截 → 页面「后端未连接 Failed to fetch」，
   而 curl 一切正常（curl 不做 CORS 校验）。同源相对路径同时解决「换端口/换 host 就坏」的部署脆弱性。
4. **CORS 默认值放宽**：`cors_origins` 默认加入 4173/8000 的 localhost 与 127.0.0.1，作为 dev/自定义部署兜底。
5. **镜像源**：首次 `docker build` 因 Docker Hub 502 失败，在 `~/.docker/daemon.json` 配 `registry-mirrors`
   （`docker.1panel.live` 实测可用）后重建成功，镜像 `cassie-demo:0.6.0` 约 309MB。
6. **容器默认降级**：`CASSIE_NO_LLM=true` → `engine=workflow`，链路完整、数值不减；
   真机 ReAct 演示用本机 uvicorn（本机 LLM 网关在容器内不可达，除非配 `host.docker.internal`）。
7. **验收证据**：容器 health `0.6.0-day6 / ui true`；POST 事件 11 步 `engine=workflow`；
   `/api/history` 有 L1+L3；`/api/drills` 3 轮 2 演进 `0.895→0.863`；
   CDP 浏览器实测：12 个楼层按钮、canvas 1848×649、场景 A 轨迹 11 步（WorkflowAgent/HITL/下发徽章）、
   广播与决策解释齐全、2D 视图 94 条路径、控制台零错误。

## 11. Day9+：官方文档核对与 HITL Rail 接入验证（2026-12-12）

- **来源核对**：克隆 AtomGit 官方仓 `openJiuwen/agent-core`（openjiuwen 0.1.22，HEAD `6b29a03`）核对 API，
  与官方 `README.zh.md` 逐项一致（见 `docs/references.md` §5）。网页正面被 WAF 拦（HTTP 418），改走 git 协议访问。
- **术语对齐**：HITL = 官方 `ConfirmInterruptRail` / `AskUserRail`（`openjiuwen.harness.rails`，Rail 拦截器）；
  轨迹 = `AgentCallbackEvent.AFTER_MODEL_CALL` / `AFTER_TOOL_CALL` 异步回调；断点续跑 = `Checkpointer` / `Session`。
- **HITL 落地边界（承接 §1 微调2）**：运行时高风险确认**仍用自研 `ConfirmDialog`**——官方 `ConfirmPayload` 只有
  `approved / feedback / auto_confirm`，表达不了「主方案 / 备选1 / 备选2」多方案选择；文档与答辩如实标注
  「官方 Rail 映射 + 自研运行时实现」，不把自研说成官方组件。
- **接入验证（C 层，代码证据）**：新增 `backend/tests/test_confirm_rail.py`，证明官方 `ConfirmInterruptRail`
  能注册到本项目 core `ReActAgent`（`register_rail` 不报错），并按 interrupt / approve / reject 三种决策工作；
  **3 passed**。依赖 `opentelemetry-exporter-otlp-proto-common`（`openjiuwen.harness.rails` 引入），仅测试用，未加入主依赖。


## 12. 2026-12-15：全楼层 3D 建模重做（数据 + 视图）

- 2F 按图补正（现代管理实验中心回到中带，南带补 合四/合三）；1F 补 电梯(东) 与 南侧女/男卫生间；
- 5–10F 房间号逐层改号（20508…21008）；11F 1105→21105（按 2+楼层+房号 规则，待 Word 复核）；
- 3D：单层聚焦正俯视相机（文字横平竖直）；叠层保留斜俯视；全楼层画墙（当前 2.4m、其余 0.9m）；加楼层号标牌；房间号单行不拆；窄房间省略人数行；
- 新规模 500 节点 / 527 边 / 204 区域 / 4771 人；A 1.012→0.654 low；pytest 37 passed 1 skipped；前端 build 通过；CDP 截图复核 1F/2F/5F/叠层。（B 数值在 §13 汇入修正后更新为 1.547→0.816）


## 13. 2026-12-15 下午：汇入算法修正 + 5F+ 不标注 + WorkSwarm 部署（用户反馈驱动）

- **出口汇入（用户指出"上一层楼下楼，下一层人会变多"）**：`split_flow.build_plans` 把出口层（1F）并入参与分配的楼层
  （`floors ∪ exit_floors`），出口利用率 = 窗口内上层人员 + 1F 本层人员共同压出口；B 场景（floors=[2,3]→[1,2,3]）
  实测 init **1.547** → main **0.816**（此前未含 1F 时为 1.188→0.797，低估了出口负载）。楼梯本身容量（100 人/min）作为
  已知限制标注，不在本轮建模。
- **3D 看不清内部（用户反馈）**：单层聚焦相机改近垂直俯视（z=34→12，文字遮挡≈0.19m 可忽略）；当前层墙体半透明
  （opacity 0.6）；叠层非当前层改 0.5m 超浅矮墙（opacity 0.3）降噪。
- **5F+ 不标房间（用户要求"不知道的房间就不要标出来"）**：3D 与 2D 对 `detail_level != detailed` 的层一律不显示
  房间名/人数/房间号文字与编号对照表（12F 由此不再被标记挡图）；2D 标题注明"该层无图纸（按 4F 同构/房间清单推定），
  房间名不标注"。
- **叠层楼层牌全可见**：标牌挂到楼板南侧外沿（楼外，z=h/2+1.2），不再被上层楼板投影遮挡；VQA 确认 1F–12F 十二块
  标牌全部可读。
- **触发场景自动切层**：点「场景 A/B」立即 `setSelectedLevel(事发楼层)`，不再等事件跑完才切（评委点场景 B 马上看到 2F）。
- **README 修正**：数据源描述由"floorplans/ 平面图"改为"venue_school.json（gen_venue_from_plans.py 派生）"，
  并更新 2F/5F+ 建模口径。
- **WorkSwarm 部署（用户要求"不能脱离比赛和实际"）**：
  1. 应用插件 `cassie-demo-panel`（workswarm-app-plugin-creator 流程：scaffold → 定制 → 安装）：侧栏面板内嵌本机
     CASSIE，带后端健康探测（WS 方法 `cassie.demo.panel.backend.status`）、可配后端地址、未启动时给启动指引；
     已安装到 `~/.jiuwenswarm/application_plugins/`（重启 WorkSwarm 生效），源码备稿 `ecosystem/workswarm-app/`。
  2. 能力扩展包 `cassie-emergency-toolkit` 通过官方 `register_plugin.py` 注册（`installed=true`），新对话勾选 chip 即用。
- **验证**：pytest **37 passed, 1 skipped**；前端 build 通过；CDP 截图 + VQA：1F 文字清晰水平无溢出、5F/12F 无房间文字、
  2D 12F 干净无对照表、叠层 12 块楼层牌全可见、场景 B 自动切 2F 且起火点/房间名可见。


## 14. 2026-12-16：WorkSwarm 资产"不兼容/不显示"的根因与修复（用户反馈）

**现象**：应用插件被宿主重命名为 `cassie-demo-panel.disabled-0211`；插件/专家/专家团在界面不显示。

**根因（逐项查证）**：
1. **应用插件 SDK 路径错误**：本宿主（source_commit 018f234）没有 `jiuwenswarm.extensions.sdk.application_plugin` 子模块，
   真实入口是 `jiuwenswarm.extensions.sdk`（转发 `agent_gateway.extensions.sdk`）→ ImportError → 宿主禁用插件。
2. **插件注册写错根目录**：`plugin-creator` 的 `register_plugin.py` 把 marketplace 写到 `~/.jiuwenswarm/domain/agent/workspace/...`，
   而宿主读取 `~/.jiuwenswarm/agent/workspace/plugins/plugin_packages/`；包本体也没复制到 `local/` → 界面不可见。
3. **专家/专家团此前只备稿未安装**（按"只放仓库"决定），宿主目录里没有它们。

**修复与验证**：
- 应用插件 `extension.py` 改为 `from jiuwenswarm.extensions.sdk import ...`（保留旧子模块 fallback）；
  用宿主 SDK 实测：`register_extensions` 成功、`FrontendContribution(iframe, entrypoint=index.html)`、3 个 WS 方法注册成功；重装到 `application_plugins/`。
- 插件/专家/专家团改用宿主真实安装 API `extension_package_manager.import_plugin_package / import_agent_template / import_agent_group`
  （params `{"path": ...}`）→ 分别落到 `plugin_packages/local/`、`agent_templates/local/`、`.agent_teams/agent_groups/local/`；
  marketplace 置 `installed=true`。
- **兼容性硬证据**：`openjiuwen.harness.resources.load_plugin_package` 解析本插件包成功（tools=7）。
- 生效条件：**重启 WorkSwarm**（启动时扫描）。本轮不自行重启（会中断当前会话），由用户重启后确认。

## 15. 2026-12-16 晚：资产自包含化与分发包（用户要求"能分发给别人用"）

- **问题**：Skill `skill.py`、插件 `_cassie_bridge.py`、专家团 `run_team.py` 原先用 `parents[3]/backend`、
  `parents[4]/backend` 定位仓库 core —— 单独拷给别人会 import 失败，工具/Skill 不可用。
- **修复**：`scripts/embed_core.py` 把 `backend/app/core` 六个模块 + `venue_school.json` 内嵌到三个资产的
  `_core/` 与 `data/`；脚本改为**内嵌优先、仓库回退**。`read_venue_tool` 改走 `_cassie_bridge.venue_api()`。
  验证：内嵌 core 与仓库 core 输出全精度相等（A 0.65414 / B 0.81644），系统 Python（无 backend）可独立跑通。
- **本机 Skill 安装**：两个 Skill 拷入 `~/.jiuwenswarm/agent/workspace/skills/`。
- **分发包**：`scripts/pack_assets.py` 输出 6 个 zip 到 `_dist_assets/`（每个含 INSTALL.md），解压冒烟全通过
  （skill 0.65414 / toolkit 7 tools / expert manifest+persona / team 19 roles / app files）。未发布 Hub（按用户要求）。

## 16. 2026-12-17：企业级运维能力 + 稳定性压测 + 3D 交互 + 输入校验（用户要求"企业可用版本、不要遗漏"）

- **运维能力（后端）**：新增 `/api/healthz`（存活）、`/api/readyz`（就绪：venue 可加载 + SQLite 可写）、`/metrics`（Prometheus 文本：请求量/延迟/引擎计数/降级/LLM 配置/uptime）；请求中间件加 `X-Request-ID`、访问日志（`CASSIE_LOG_JSON` 可选单行 JSON）、请求体上限 `CASSIE_MAX_BODY_BYTES`（超限 413）、可选 API Token 鉴权 `CASSIE_API_TOKEN`（`/api/*` 需 `X-API-Token`/Bearer，探针与指标豁免）。`/api/health` 增加 `ops` 字段暴露运维配置与 uptime。
- **部署件（deploy/）**：`docker-compose.prod.yml`（非 root uid 10001、`no-new-privileges`、json-file 日志轮转 10m×3、CPU/内存限制、HEALTHCHECK 用 `/api/healthz`、仅绑 127.0.0.1）、`nginx/cassie.conf`（TLS1.2/1.3 + HSTS + 安全头 + gzip + **SSE location 关闭 proxy_buffering** + 探针免日志）、`systemd/cassie.service`（非容器部署，含 ProtectSystem/PrivateTmp）、`.env.production.example`。Dockerfile 改为**非 root 运行**（`cassie` uid 10001，`/repo` `/data` 属主）。
- **备份/压测脚本**：`scripts/backup_db.py`（sqlite3 在线备份 + `PRAGMA integrity_check` + 保留 N 份；修复 Windows 下 tmp 文件句柄未关导致 replace 占用的问题——显式 close）；`scripts/stress_test.py`（≥20 次事件串行/窗口压测，统计成功率/P95/引擎/主方案利用率，输出 JSON+JSONL；兼容详情里 `steps` 为整数）。
- **3D 交互**：新增"俯视复位"按钮（`resetToken` 触发 FitView 重设相机）；点击房间高亮（emissive）+ 右下角浮层显示房间名/类型/人数，点空白清除。
- **输入校验（规格 §13）**：`POST /api/events` 增加 severity∈[0,1]、crowd_scale∈[0,10]、development_speed∈[0,1] 的 400 校验（此前会接受负数/超大值）；新增 `tests/test_validation.py` 9 项（404/400/422）。
- **测试**：`pytest` **52 passed, 1 skipped**（新增 test_ops 6 项 + test_validation 9 项）；压测冒烟 2/2 dispatched（2.2–3.1s，11 步，主方案 0.65414）；备份脚本实测 1892KB + 完整性 OK。
- **运维手册**：`docs/operations.md`（部署拓扑/配置项表/升级回滚/监控告警(Prometheus 抓取+告警规则)/日志/备份恢复/安全/容量/多建筑接入/排障表）。

### 16.1 2026-12-17 续：30 分钟压测 / 排障 Skill / 官方 issue-PR / drill 回填

- **稳定性压测（P0 证据）**：`scripts/stress_test.py --count 20 --interval 90` 完整跑完，**20/20 dispatched，成功率 100%**，wall 1764.1s（≈29.4min），单事件耗时 min 2.18s / avg 2.7s / **P95 3.1s** / max 3.28s；日志 `stress_logs/stress_20261217_093014.json` 与 `.jsonl`。
- **排障 Skill**：新建 `cassie-demo-playbook`（SKILL.md + 3 篇 references：r3f 白屏定位/回退、CDP 逐帧录屏+ffmpeg 烧字幕、FastAPI 企业运维骨架；scripts：record_frames.ps1 / make_video.py / backup_db.py），已装到 `~/.jiuwenswarm/agent/workspace/skills/` 可直接调用，同时随仓库 `ecosystem/skills/cassie-demo-playbook/` 分发。
- **官方 issue/PR（真实链接）**：仓库 GitHub 官方组织为 `openJiuwen-ai/agent-core`（默认分支 develop）。
  - Issue #4005：Runner 同名资源静默复用 + 非主线程 run_agent 报 no current event loop → https://github.com/openJiuwen-ai/agent-core/issues/4005
  - PR #4006：ToolCard.name 必须 ASCII `[a-zA-Z0-9_-]` 文档补充（1 行）→ https://github.com/openJiuwen-ai/agent-core/pull/4006
- **drill 回填**：视频扩为 **2:08**（新增演练自演进段：3 轮人流 + 演进前/后对比 + 无改善回滚）、新增截图 `07_drill_evolution.jpg`、PPT 第 10 页换为 drill 新图；提交包同步更新。

## 17. 2026-12-17 晚：版本串 Day11、应用市场验收闭环、资产清理

- **版本串**：`APP_VERSION` 0.6.0-day6 → **0.11.0-day11**（compose/Dockerfile 镜像 tag → `cassie-demo:0.11.0`；
  architecture/deployment/events_pipeline/technical_solution 的“当前版本”同步；README 的 Day6 历史段与本节之前的历史记录保留旧值）。
- **应用市场启动验收（脚本化）**：`app_market.list` → `stop{app_id,instance_id}` → `start{app_id}` 实测：
  实例 `27b5aa2c…`、port 8080、state running；`/index.html` `/cassie/` `/api/health` 均 200，CDP 截图“后端在线”。
  同时修复两处真实缺陷：①服务端必须位于 `scripts/app_server.py`（否则市场走纯静态托管、代理 404）；
  ②`ROOT` 自适应 `scripts/` 或根目录（否则端口在听但请求 000）。应用版本 1.0.1。
- **清理**：删除本机 `~/.jiuwenswarm/application_plugins/cassie-demo-panel`（左下角旧插件；保留 `codearts-free-models`），
  清理仓库与工作区 `_tmp_*` 临时文件；playbook 新增 `references/app-market-acceptance.md`。
