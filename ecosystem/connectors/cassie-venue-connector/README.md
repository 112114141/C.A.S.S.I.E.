# CASSIE venue 连接器（cassie-venue-connector）

> 类型：连接器（规格 §9.4 可选加分）｜ 把建筑草稿 JSON 规范化为 CASSIE venue 标准结构。

## 1. 用途

接入新建筑时，把你的草稿（楼层 / 节点 / 边 / 区域）校验并补默认值，产出可直接被
`backend/app/core/venue.py::load_venue` 加载的 `venue.json`，进而喂给
`cassie-evacuation-router`（Skill）或 `cassie-emergency-toolkit`（插件工具）。

## 2. 用法

```bash
python convert.py --in examples/sample_draft.json                 # 只校验并打印摘要
python convert.py --in examples/sample_draft.json --out venue.json --pretty
python -m pytest tests/test_connector.py -q                       # 2 passed
```

退出码 0 = 通过并输出标准结构；1 = 校验失败并列出 errors。

## 3. 输入 / 输出

- **输入草稿**：`{id?, name?, size_m?:{w,h}, floors:[{level, name?, nodes[], edges[], areas[]}]}`
  - 节点：`{id, x, y, type, capacity_per_min?, to_level?}`
  - 边：`{from, to, length_m, width_m?, capacity?, cross_floor?}`
  - 区域：`{id, name, type, people, anchor:{x,y}}`
- **输出标准 venue**：补默认值（`width_m=2.0`、`capacity=150`、`type="corridor"/"classroom"`、`size_m` 默认 62.5×34.0），并保证：
  - 节点 id 全局唯一；边端点存在；楼层 level 不重复；people 为非负整数。
- **摘要**：floors / levels / nodes / edges / areas / people。

## 4. 用在项目里

- `tests/test_connector.py` 验证：转换后的文件能被主仓 `load_venue` 真实加载（出口容量、楼层、区域数对得上）；
- 与插件里的 `venue_connector` 工具互补：工具做在线结构校验，本连接器做离线规范化落盘；
- 复用价值：任何“建筑/场所 JSON → CASSIE 标准图”的接入场景。

## 5. 限制

- 只做结构校验与默认值填充，不做图纸识别/坐标换算（图纸解析见仓库 `docs/floorplan_extraction.md`）；
- 不做拓扑连通性修复：缺边/断路会如实保留，由后续算法报 blocked。
