---
name: floorplan-to-building-model
description: >-
  从一个建筑的平面图（jpg/png/pdf/扫描件）和楼层信息，生成"可计算、可渲染"的楼体数据模型（结构化 venue JSON）
  与可交互 3D 预览页。当用户说"我有一堆房子/楼栋平面图，帮我建个 3D 楼体模型/楼层模型"、
  "把平面图转成能用代码驱动的建筑数据"、"做楼宇/校园的可视化底座（楼层/房间/门/楼梯/出口）"时使用。
  也适用于应急疏散、楼宇运维、数字孪生、物业可视化等需要"平面图→结构化空间"的场景。
description_cn: 平面图 → 结构化 venue JSON + 3D 楼体预览（楼层/房间/门/楼梯/出口的通用建模流程）。
---

# 平面图 → 楼体模型（floorplan-to-building-model）

目标：把"一张张平面图 + 楼层清单"转成**结构化、可计算、可渲染**的建筑模型，而不是只在 PPT 里贴图。
产物 = `venue.json`（唯一数据源）+ 一个可直接打开的 3D 预览页；后续疏散、运维、数字孪生都基于这份 JSON。

## 何时用 / 产出什么
- 用户给平面图（或只有房间清单）要"建 3D 楼体 / 楼层模型 / 可视化底座"。
- 产出：`venue.json`（见 `references/venue-data-model.md`）+ `preview.html`（`scripts/render_preview.html` 读 JSON 渲染）+ 校验报告。

## 工作流（先问清再动手）
1. **收集输入**（缺就先问，别猜）：楼层数、每层尺寸（长×宽，无则用标准门宽 0.9m 标定）、层高、
   房间名/用途/人数、门洞、楼梯位置、安全出口及容量；图纸清晰度（≥1500px 宽）。
2. **识别/整理房间**：对每张图做 OCR/视觉核读，得到"房间带/走廊带"顺序与房间清单；
   图纸没有精确尺寸时，用"房间带（北/中/南）+ 走廊带"拓扑 + 按面积权重分配宽深来近似（如实标注为拓扑近似，不是施工图）。
3. **生成结构化数据**：`scripts/gen_venue_template.py` 从 `rooms.json/csv` 生成 `venue.json`
   （房间→area 矩形 box、门→door 节点、出口→exit 节点带 capacity、楼梯→stair 节点、走廊连通；上北下南、单位米）。
4. **校验**：`scripts/validate_venue.py venue.json`（节点连通、出口可达、人数汇总、面积合法、无重叠越界）。
5. **渲染预览**：`scripts/render_preview.html` 打开即看（楼层切换、房间名/人数、出口、2D 平面），用 CDP 截图目检。
6. **分级策略（大建筑必用）**：1–4 层详建（房间名/人数），5–10 层同构克隆（只改房间号），11 层以上简化；
   在数据里用 `detail_level: detailed|same_as_4f|simplified` 标注，UI 对简化层加 `*`。真实图纸不入库，只提交派生 JSON（隐私合规）。

## 关键规则
- **单位统一米**、坐标 `x→东、y→北`（渲染时 z 取 -y 以符合"上北下南"），层高单独字段。
- **可计算优先**：房间是矩形 `box`（x0,y0,x1,y1），门/出口/楼梯是带坐标的节点，图结构能直接跑最短路。
- **不伪造**：图纸没有的尺寸要标注"近似/拓扑"，人数来源要写清楚（实测/估算/标准值）。
- **数据驱动**：改 `venue.json` 增删房间/改出口，3D 与计算随之变化，禁止把模型写死在前端。

## 参考与脚本
| 文件 | 何时读/用 |
|---|---|
| `references/input-spec.md` | 开项目前：平面图与楼层信息如何准备、如何标定尺寸 |
| `references/venue-data-model.md` | 写/改 JSON 时：完整字段、类型、示例 |
| `references/geometry-rules.md` | 建模时：房间带/走廊带、门/楼梯/出口、坐标与近似规则 |
| `scripts/gen_venue_template.py` | 从 rooms.json 批量生成 venue.json |
| `scripts/validate_venue.py` | 生成后必跑：连通性/可达性/人数/面积校验 |
| `scripts/render_preview.html` | 3D 预览（three.js 单文件，读同目录 venue.json） |
| `scripts/venue_schema.json` | 数据结构 JSON Schema |

## 验收标准
- `validate_venue.py` 全部 PASS；预览页楼层可切换、房间名/人数可读、出口可见；截图无空白/错位。
- 交付说明写清：楼层范围、哪些层详建、哪些同构/简化、尺寸来源（图纸/标定/近似）。
