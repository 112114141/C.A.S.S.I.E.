# 示例数据说明

本作品的所有示例数据都在仓库内可直接复现，不依赖外部数据库或第三方数据服务。

## 1. 场所数据 `backend/app/data/venue_school.json`

| 项 | 值 |
| --- | --- |
| 场所 | 应急管理大学 · 致远楼 |
| 楼层 | 12 层（`level` 1–12，层高 3.75m） |
| 平面尺寸 | 62.5m × 34.0m（每层） |
| 节点 / 边 | 500 / 527（`corridor` / `stair` / `door` / `exit` / `elevator`） |
| 功能区域 | 204 个（`area.box` 为矩形包围盒，含 `type` 与 `people`） |
| 在楼人数 | 4771 人（按区域人数汇总） |
| 安全出口 | 仅 1F 4 组：北门 480、大厅正门 400、东门 80、南门 80（人/分） |
| 精建范围 | **仅 1–4 层**（`detail_level=detailed`，依据 Word 汇总 + 4 张楼层图逐图复核） |
| 复用层 | 5–10 层 `detail_level=same_as_4f`（与 4 层同构，复用 4F 房间拓扑） |
| 简化层 | 11–12 层 `detail_level=simplified`（前端楼层条与 3D 视图标注 `*`） |

字段说明见 `docs/floorplan_extraction.md`；楼层几何由 `backend/app/data/gen_venue_from_plans.py` 从图纸派生，
**真实图纸不入库**（仅提交派生 JSON），来源与口径见 `docs/decisions.md §8`。

> 说明：房间宽深是按权重分配的**拓扑近似**（图纸不带尺寸），用于疏散路径与容量计算足够，但不是施工图复刻。

## 2. 预设事件（前端两个按钮，等价于两条 POST）

| 场景 | 参数 | 预期结果 |
| --- | --- | --- |
| A · 1F 合教二火灾（低风险 → 自动下发） | `floor=1, x=8.75, y=9.5, severity=0.35, crowd_scale=1.0, floors=[1,2]` | 危险半径 8.84m、暴露 81.5 人、最近出口 19.7m、风险 `low`(0.312/100%)、主方案最大出口利用率 0.654、约 4.8 min 疏散、自动下发并生成广播 |
| B · 2F 机房火灾（高风险 → 人工确认） | `floor=2, x=23.7, y=19.0, severity=0.85, crowd_scale=1.4, floors=[2,3]` | 风险 `high`、状态停在 `awaiting_confirm`，弹窗展示主方案/备选 1/备选 2 的利用率与耗时，确认后按所选方案广播并写审计 |

对应 curl 见 `docs/deployment.md §5.4`。

## 3. 演练（自演进）输入

```json
{"venue_id":"venue_school","floor":3,"x":8.75,"y":9.5,"type":"fire","severity":0.6,"rounds":3}
```

- 3 轮不同人流系数各跑一遍完整算法，输出每轮 `max_utilization` / `evac_time` / `warning`；
- 有预警轮次时演进参数并**第 4 遍复跑校验**，无改善则回滚（`kept=false` + `reason`）；
- 实测：3F `0.898 → 0.885`（−1.45%）、1F `0.900 → 0.897`（−0.33%）、容器内 3F `0.895 → 0.863`。

## 4. 记忆库 `cassie_memory.db`（SQLite）

| 层 | 表 | 内容 |
| --- | --- | --- |
| L0 | `raw_logs` | 每步轨迹原文（SSE 回放同源） |
| L1 | `event_summaries` | 事件摘要（楼层/类型/严重度/最大利用率/疏散时长） |
| L2 | `structured_decisions` | 结构化决策 JSON（完整结果 + 演进记录） |
| L3 | `venue_profiles` | 场所画像（事件数、历史最大人流、最大利用率、拥堵出口） |
| 审计 | `audit` | 确认/驳回记录（操作人、方案、理由、时间 +08:00） |

- 首次启动自动创建；容器内路径 `/data/cassie_memory.db`（`CASSIE_DB_PATH` 可覆盖，挂 `cassie_data` 卷）。
- 清空历史：删除该文件后重启服务即可（不影响场所数据）。

## 5. 可复现性

- 环境：Python 3.12 + `backend/requirements.txt`（openjiuwen==0.1.22）；Node 22（仅构建前端）。
- 不需要模型也能跑完整链路：`CASSIE_NO_LLM=true` → `WorkflowAgent` + 规则模板，算法数值与真机一致。
- 一键部署：`docker compose up -d --build`，默认 `CASSIE_NO_LLM=true`、单端口 8000、数据卷持久化。