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
