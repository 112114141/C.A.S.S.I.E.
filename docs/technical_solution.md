# 核心技术方案

> 团队：四校联盟CASSIE ｜ 作品：C.A.S.S.I.E. ｜ 版本：0.11.0-day11 ｜ 更新：2026-12-11

## 1. 方案概述

CASSIE 把「教学楼突发事件疏散」拆成两件事，分别交给两类组件：

- **谁来编排**：openjiuwen 的 `ReActAgent`（模型自主选工具）或 `WorkflowAgent`（固定图），失败回退纯规则；
- **算得对不对**：一套可复算的算法库（危险半径、Dijkstra 路径、min-max 分流、风险分级），
  同一个 `DecisionRun` 对象被三级引擎共用，**换引擎不换数值**。

对外只有一个入口：`POST /api/events` → SSE 逐步推送轨迹 → 高风险时人工确认 → 广播下发 → 四层记忆落库。
演示场景锁定两栋楼内的两个典型点位（1F 合教二低风险、2F 机房高风险），灾种以火灾为主、踩踏为并发风险，
毒气/爆炸/化学泄漏以模板形式预留（`threat_model.py` 的 `TYPE_CN` 与 severity 映射）。

## 2. 核心模块与关键技术实现

### 2.1 危险半径与暴露人群（`core/threat_model.py`）

```
R = R0 · (0.5 + s) · (1 + 0.3 · v · t)
R0 = 8 m（基准半径）  s = severity（0–1）  v = development_speed  t = 5 min（演示用扩散时长）
影响比例 ratio = clamp(1 − d / R, 0, 1)    d = 节点到火源的距离
```

- 受影响节点按 `ratio` 加权，暴露人数 = Σ 区域人数 × ratio（1F 场景：s=0.35 → R≈8.84 m，暴露 81.5 人）。
- 该式与规格书 §6.1 一致；`t` 固定 5 分钟是为了演示可解释（答辩说明可配置）。

### 2.2 多源疏散路径（`core/graph.py`）

- 对每个区域，从「本层出口（1F）或楼梯口（上层）」作为多个源点跑 **Dijkstra**；
- 代价 = `length · (1 + congestion) · danger_penalty`：距离为主，拥堵与危险区做惩罚项；
- 输出每个区域的候选路径（含长度、途经节点、目的出口），供分流与 2D/3D 绘制复用。

### 2.3 防踩踏分流（`core/split_flow.py`，核心创新）

目标：**最小化最大出口利用率** `max(出口人数 / (容量_per_min × 总疏散时长))`。

- 容量（人/分）：北门 480、大厅正门 400、东门 80、南门 80；
- 迭代方式：**按区域组批量转移**（每轮把最拥挤出口的一组区域挪到次拥挤出口），最多 10 轮；
- 输出 main / alt1 / alt2 三套方案：
  - main：min-max 优化解；
  - alt1：单出口集中（极端对比，用于展示为什么不能都走一个门）；
  - alt2：按距离就近分配（保守解）；
- **出口负载含出口层本层人员**：上层人员经楼梯汇入 1F 后与 1F 本层人员共用同一批安全出口（"上一层下楼，下一层人会变多"），因此分流时参与楼层 = 受影响窗口 ∪ 出口层（1F）。
- 实测：1F 合教二事件初始最大利用率 1.012 → 主方案 **0.654**（-35%）；2F 机房（floors 2–3）1.547 → **0.816**。

### 2.4 风险分级与置信度（`core/risk_rules.py`）

```
score = 0.4·severity + 0.3·人员密度 + 0.2·暴露比 + 0.1·(1 − 最近出口距离归一)
```

判 high 的任一条件：`score ≥ 0.75` / `severity ≥ 0.75 且密度 > 4 人/㎡` / 距最近出口 < 15 m。
置信度 `confidence = 0.5 + 0.3·数据完整度 + 0.2·算法一致性`（缺楼层/缺出口数据会降置信度）。
实测：场景 A low（0.313，置信度 100%）；场景 B high（风险分 0.521、主方案 0.816，触发 `hazard_near_exit<15m`）。

### 2.5 引擎门面与三级降级（`agents/engine.py`）

```
run_decision(run, emit)
  ├─ ReActAgent（llm_ready && openjiuwen 可用 && engine in auto|react）
  │    成功判定：无异常 且 至少调用 3 个工具 → flush buffer
  │    成功但工具没调全 → _fill_missing() 补算，标「（补算）· openjiuwen WorkflowAgent」
  ├─ WorkflowAgent（openjiuwen 可用）
  │    失败回退 Runner.run_workflow
  └─ 规则（RULE_STEPS 固定 6 步）
```

要点：**所有步骤先写 buffer，整级成功才 flush**；失败立即 `buffer.clear()`，前端不会看到半截轨迹。
`/api/health` 与事件详情都带 `engine{engine,mode,tool_calls,model_calls,filled_steps,degraded,error}`，
让「这一步是 AI 还是规则」可核验。

### 2.6 人工确认（HITL，`core/orchestrator.py` + `ConfirmDialog`）

- 风险 high → `state=awaiting_confirm`，状态灯 `emergency`，向 SSE 推三个方案的利用率对比；
- 前端弹窗：确认下发 / 驳回（记 reason）/ 采用备选（`plan_id=alt1|alt2`）；
- 阻塞等待 300s，超时 `expired`；选择备选时按新方案重新生成广播与解释，并写入审计表；
- 弹窗常挂载 + 隐藏态按钮 `disabled`，避免程序化点击导致 409（`event state is running, not awaiting_confirm`）。

> **与官方 HITL 的关系**：openjiuwen 官方提供 `ConfirmInterruptRail` / `AskUserRail`（`openjiuwen.harness.rails`，
> 基于 Rail 拦截器：`Runner.run_agent` 返回 `result_type="interrupt"` 后带 `InteractiveInput` 恢复执行）。
> 其 `ConfirmPayload` 只有 `approved / feedback / auto_confirm`，无法表达本项目的「主方案 / 备选1 / 备选2」多方案选择，
> 故运行时用自研 `ConfirmDialog`；官方 Rail 的**可接入性**已由 `backend/tests/test_confirm_rail.py` 验证（3 passed），
> 后续若要给「广播下发」这类敏感工具加工具级确认，可直接 `register_rail(ConfirmInterruptRail(tool_names=[...]))`。

### 2.7 演练自演进（`core/drills.py` + `POST /api/drills`）

- 3 轮人流（×1.0 / ×1.25 / ×1.5）各跑一遍完整算法，记录当轮最大出口利用率与拥堵出口；
- 超过预警线（**warn 0.85 / red 0.9**）即演进：拥堵出口容量系数 ×1.05（增开应急通道）+ 其他出口分流权重 +1；
- **第 4 遍复跑校验**：无改善即回滚（`kept=false` 记原因），避免「改了参数反而更差」；
- 与规格的差异（已在接口 `note` 与 UI 底部写明）：规格「容量系数 −5%」会抬高利用率，与「演进后数值下降」矛盾，
  DEMO 改为 +5%；同时 min-max 已把最大利用率压在 ≤0.9，故把触发线从「>0.9」调整为 0.85（warn）/0.9（red）。

### 2.8 记忆与审计（`core/memory.py`）

SQLite（WAL）：`raw_logs`（L0）、`event_summaries`（L1）、`structured_decisions`（L2）、`venue_profiles`（L3）+ `audit`。
**先落库再置终态**，保证前端看到 `dispatched` 时 `/api/history` 已可检索；L3 画像用于「历史参照」卡片。
容器部署时用 `CASSIE_DB_PATH` 把库指到挂载卷（避免 volume 遮蔽镜像内的 `venue_school.json`）。
- **官方对应**：`JiuwenMemory`（L0–L3 记忆）+ `Checkpointer`（Session 断点持久化）。本 DEMO 用 SQLite 等价实现，`memory.py` 预留替换点；未接官方记忆服务（理由见 §6 与 `ecosystem/ecosystem_report.md` §1.3）。

## 2.9 灾种参数化与实时人流分流（Day11）

**灾种参数化**（`core/threat_model.py`、`core/risk_rules.py`）：
| 灾种 | 模型 | R0 / 时间 | 风险规则 |
| --- | --- | --- | --- |
| 火灾 fire | 随时间增长 | 8m / 5min | 基准权重 |
| 拥挤踩踏 panic | 无空间半径，密度驱动 | 0 / — | 密度≥5 触发 high |
| 有毒气体 gas | 扩散更快更远 | 12m / 10min | 距出口<20m 判 high |
| 爆炸 explosion | 瞬时冲击不累积 | 14m / 瞬时 | 距出口<25m 判 high |
| 化学品 chemical | 持续泄漏 | 16m / 15min | 距出口<20m 判 high |

广播文案按灾种给不同行动指引（毒气上风向/防毒面具、化学品脱污/封控下风、爆炸防二次爆炸、踩踏停止拥挤）。

**实时人流分流**（`core/realtime.py`，`POST /api/algo/realtime`）：30s 步进；区域释放速率 = 剩余/ETA（前 1 分钟渐入、
单区域门限 40 人/分）；出口按 `capacity/min × Δt` 限流并排队；利用率 > 0.9 时把“最慢且人最多”的区域动态改分配给最空出口；
尾部清算保证 `疏散+剩余=总人数`。输出逐帧 + 再分配事件。实测：A 1425 人 100% 疏散、再分配 4 次（静态 0.654）；
B 940 人 100%、再分配 7 次（静态 0.816）。峰值利用率 1.0 表示出口饱和（瓶颈在出口，正是防踩踏要解决的问题）。

## 3. Agent 任务执行及协作机制

### 3.1 执行流程

| 阶段 | 执行者 | 产物 |
| --- | --- | --- |
| 建事件 | `POST /api/events` + 输入校验 | `evt_xxx`，state=running |
| 编排决策 | ReActAgent / WorkflowAgent / 规则 | 1–5 步算法结果 + 6–7 条轨迹 |
| 风险分支 | orchestrator | high → awaiting_confirm；中低 → 自动下发 |
| 人工确认 | 值班员（前端弹窗） | approve / reject / choose_alt + 审计 |
| 广播下发 | orchestrator / WorkflowAgent | 中文广播文案（广播/短信/App 三通道） |
| 落库 | memory | L0–L3 + audit，state=dispatched |
| 自演进 | `/api/drills` | 演进前后对比、每轮明细、回滚原因 |

工具调用契约（`agents/tools.py`）：9 张 ToolCard，名字即 id（**必须 ASCII**，中文写 description），
参数全可选（`_obj` 生成宽松 schema），工具内部直接调 `DecisionRun` 的步骤方法（带缓存）。

### 3.2 协作机制

- **模型 ↔ 工具**：`ReActAgentConfig` 设 `max_iterations=8`、`parallel_tool_calls=False`；system prompt 要求
  「每步只调一个工具，先写一句目的」，实测一次事件 6 次工具、7 次模型调用，无补算。
- **Agent ↔ Agent**：ReActAgent 失败即整段丢弃，转 WorkflowAgent；两者共用 `DecisionRun`，数值等价。
- **Agent ↔ 人**：高风险必须人工确认才下发（规格 5.6），Agent 不越过人；HITL 分支在 orchestrator 线程，
  Workflow 图里的分支节点只做判定（不长期挂起），UI 上如实标注两类组件。官方 HITL 为 Rail 拦截式
  （`ConfirmInterruptRail` / `AskUserRail`）；本项目多方案选择用自研弹窗，边界见 §2.6。
- **Agent ↔ 记忆**：决策完成后统一落库，下次同场所事件可在「历史参照」看到上次的最大利用率与疏散时长。

## 4. 多模态交互实现

- **3D**：three.js + r3f，正交相机 + 自动取景；浅色沙盘（墙体 #7d92ad、当前层亮蓝 #2563eb 实体边框）；
  「3D 单层聚焦」与「3D 分层展开（双列 6+6）」两种模式；房间标签用 canvas 纹理 sprite，避免 drei `Html` 崩溃。
- **2D**：原生 SVG，**上北下南**（屏幕 y = h − 数据 y），房间带/走廊带交替布局与图纸一致；出口中文名 + 利用率
  标在楼外，配 10 m 比例尺与指北针。
- **轨迹**：SSE 帧带 `component`，前端徽章区分 ReActAgent（蓝）/ WorkflowAgent（青）/ HITL 分支（灰）/ 补算（黄）。
- **语音**：`speechSynthesis` 播报中文广播（需系统中文语音包）。

## 5. 个性化与会话管理

- **场所画像驱动**：L3 `venue_profiles` 记录该场所历史最大人流、最大利用率、平均疏散时长、拥堵出口，
  `/api/history` 在决策面板以「历史参照」呈现，供值班员对比。
- **会话粒度**：一次事件 = 一个会话（`evt_xxx`），前端通过 SSE `follow=1` 断线重连会重放已有轨迹；
  状态灯（standby/awake/emergency/recovering）反映编排器全局状态。
- **参数个性化**：`CASSIE_*` 环境变量覆盖 provider/base/key/model/engine/no_llm，同一镜像可接不同模型。

## 6. openJiuwen 框架及生态能力使用说明

| 能力 | 用法 | 证据 |
| --- | --- | --- |
| ReActAgent | 自主编排 7 个算法工具，回调采集思考与工具出入参 | 轨迹 7 步 component=`openjiuwen ReActAgent`；`tool_calls=6 / model_calls=7` |
| WorkflowAgent | 固定图 + 条件边（high → await_confirm，low → auto_dispatch） | 降级时 8 步 component=`openjiuwen WorkflowAgent` |
| ToolCard / LocalFunction | 9 张卡，refresh 注册，参数宽松 schema | `agents/tools.py` |
| Runner | `run_agent` / `run_workflow` / `resource_mgr`（含 remove 释放） | `agents/{cdm,flow}.py` |
| HITL（官方 Rail） | `ConfirmInterruptRail` / `AskUserRail` 可注册到 core ReActAgent；运行时高风险用自研多方案 ConfirmDialog（如实标注边界） | `backend/tests/test_confirm_rail.py` 3 passed |
| 生态贡献 | 三级降级 + buffer 范式、WorkflowComponent 节点范式、官方 Rail 接入验证、issue/PR 草案（已对照 AtomGit `openJiuwen/agent-core` 0.1.22） | `ecosystem/`、`docs/decisions.md` §9/§11 |

未使用 `JiuwenMemory`（自研 SQLite 四层替代，替换点已留）；19 Agent 全量为设计愿景，当前落地核心子集。

## 7. 关键创新点与技术特色

1. **min-max 区域组分流 + 三方案对比**：不是「最近出口」直觉解，而是压最大利用率；1F 实测 1.012 → 0.654。
2. **三级降级 + buffer 提交**：LLM 挂了数值不减、轨迹不脏；补算步如实标注，不伪装成模型输出。
3. **决策全过程可核验**：思考 / 工具 / 观察 / 组件 / 引擎计数全部推给前端，答辩可现场复算。
4. **带校验的自演进**：演练 3 轮人流 → 超预警线演进 → 复跑校验 → 无改善回滚（不是「调了就宣称更好」）。
5. **HITL 与 Agent 的边界清晰**：Agent 只到「建议+待确认」，下发按钮永远在人手里。

## 8. 执行可靠性

| 风险 | 处理 |
| --- | --- |
| LLM 不可达/超时 | `submit(..., timeout=90)` + 三级降级；`/api/engine` 暴露 `llm_error` |
| 模型少调工具 | `_fill_missing` 补算并标注 |
| 重复事件串号 | workflow/agent 唯一 id + 跑完释放；工具 `add_tool(refresh=True)` |
| 非主线程无 loop | `agents/runtime.py` 常驻 daemon loop |
| 3D WebGL 不可用 | `SceneBoundary` 错误边界 + `webglAvailable()` 自动切 2D |
| canvas 尺寸 0（黑屏） | `.scene3d-host` 撑满 + resize 触发重测（实测 1040×379） |
| 确认接口 409 | 隐藏态按钮 disabled + 409 自动重试 |
| 未知场所/非法入参 | 404 / 400 明确返回 |
| 回归 | `pytest` 57 passed, 1 skipped；真机链路 `test_react_live.py` 78s 通过 |

## 9. 当前实现范围、已知限制及后续规划

### 9.1 当前实现范围

- 场所：应急管理大学致远楼，**12 层**；**仅 1–4 层按图纸精建**，5–10 层同构 4F，11–12 层简化（UI 标 `*`）；
- 灾种：火灾（主）+ 踩踏（并发风险）；毒气/爆炸/化学泄漏为模板预留；
- 场景：1F 合教二（低风险自动下发）、2F 机房（高风险人工确认）；
- 能力：事件链路、SSE、确认、广播+语音、2D/3D、历史参照、演练自演进、单容器部署。

### 9.2 已知限制

- **图纸信息**：房间尺寸与进深按权重分配（图纸无标注），3D/2D 为演示示意，不是施工图复刻；
- **三处图文不一致**：3F 合三/合四、1F 第七阶梯教室、4F 20404，当前**以图为准**，Word 若为准需回改；
- **可视化观感**：3D 整栋缩小时的层级辨识度、标签密度仍在打磨（已列入 backlog，用户要求后续再优化）；
- **LLM**：本机网关模型 `deepseek-v4.1-flash-1017` 仅本机可用；评委环境需 `CASSIE_NO_LLM=true` 或公网 key；
- **语音**：`speechSynthesis` 的实际发声依赖演示机中文语音包，未做全机型验证；
- **演练数值**：1F/2F 场景演进空间小（min-max 已接近最优），3F 场景改善更明显（0.898→0.885，-1.45%）。

### 9.3 后续规划

1. 接入官方 `JiuwenMemory`（替换 `core/memory.py` 存储层）；
2. 把「参数级自演进」升级为 Skills/Agent 级自演进（基于 openjiuwen 演进能力）；
3. 补齐 5–12 层图纸（若拿到），把 same_as_4f / simplified 换成精建；
4. 提交生态 issue/PR（见 `ecosystem/openjiuwen_issue_draft.md`）；
5. 录制 1080P 演示视频（≤5 min，带字幕）与答辩 PPT（10–25 页）。