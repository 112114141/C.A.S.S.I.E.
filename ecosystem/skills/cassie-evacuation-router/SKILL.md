# cassie-evacuation-router

> 把 CASSIE 的**防踩踏多出口分流算法**封装成可独立运行的 CLI 技能：输入「建筑图数据 + 一个突发事件」，
> 输出「三套疏散方案 + 风险分级」。**不依赖 FastAPI、不依赖大模型**，纯 Python 标准库即可跑。

## 1. 一句话

给定一栋楼的节点/边/区域图（venue.json）和一个事发点（楼层 + 坐标 + 严重度），
用 **Dijkstra 最短路 + min-max 出口分流优化**算出让**最大出口利用率最小**的疏散方案，
并给出主方案 / 单门集中 / 就近分配三套对比与风险等级。

## 2. 输入 / 输出

### 输入（二选一）
- `--event event.json`：一个事件对象
- 或命令行参数：`--floor --x --y --type --severity --crowd --development-speed [--floors ...]`

事件字段：

| 字段 | 类型 | 说明 | 默认 |
| --- | --- | --- | --- |
| `floor` | int | 事发楼层 | 1 |
| `x`,`y` | float | 事发点平面坐标（米） | 34, 14 |
| `type` | str | `fire`/`panic`/`gas`/`explosion`/`chemical` | fire |
| `severity` | float | 严重度 0–1（影响危险半径） | 0.35 |
| `crowd_scale` | float | 人流倍率 | 1.0 |
| `development_speed` | float | 发展速度 0–1（影响半径随时间扩张） | 0.2 |
| `floors` | int[] | 受影响楼层（缺省按火源层上下自动取窗） | 自动 |

`--venue custom.json` 可换任意同结构建筑图；缺省用主仓内置 `backend/app/data/venue_school.json`（应急管理大学致远楼，12 层）。

### 输出（JSON）
```
{
  "event_id": "...", "created_at": "...",
  "input":  { ... 事件回显 ... },
  "threat": { "radius": 8.84, "affected": 9, "exposed": 81.5 },
  "plans":  {
    "main": { "routes":[{"area_id","exit_id","path":[..],"time_min","people"}], "max_utilization", "exit_utilization", "est_total_time_min" },
    "alt1": { ... 单门集中（极端对比） ... },
    "alt2": { ... 就近分配（保守解） ... },
    "initial_max_utilization": 1.012
  },
  "risk":   { "level":"low|medium|high", "score", "confidence_pct", "nearest_exit_m", "rules":[...] }
}
```

## 3. 依赖

- Python 3.11+，**仅标准库**（见 `requirements.txt`）。
- 算法复用主仓 `backend/app/core`（`graph.py` / `split_flow.py` / `threat_model.py` / `risk_rules.py` / `pipeline.py`），
  与 DEMO 运行时同一套 `DecisionRun`，因此**同一输入得到同一组数值**（评委可复算）。
- 脚本按 `__file__` 位置自动定位同仓 `backend/`，需保持本目录在 `<repo>/ecosystem/skills/cassie-evacuation-router/` 下。

## 4. 调用示例

```bash
# 场景 A：1F 合教二 低风险（自动下发）
python skill.py --floor 1 --x 34 --y 14 --type fire --severity 0.35 --crowd 1.0 --pretty

# 场景 B：2F 机房 高风险（需人工确认）
python skill.py --floor 2 --x 20 --y 9 --severity 0.85 --crowd 1.4

# 用事件文件 + 自定义建筑图
python skill.py --venue my_venue.json --event event.json
```

Python 调用（把它当库用）：
```python
from skill import run_evacuation
result = run_evacuation({"floor": 1, "x": 34, "y": 14, "severity": 0.35}, venue_path=None)
print(result["plans"]["main"]["max_utilization"], result["risk"]["level"])
```

## 5. 已知限制

- 需要符合本项目 schema 的建筑图（`floors[].nodes/edges/areas`）；非该结构需先转换（可另写连接器）。
- `time_min` 是「路径长度/速度 + 出口排队」的工程近似，非 CFD/社会力仿真；用于方案对比与演示，不作施工图级设计依据。
- `severity/crowd_scale` 由使用者给定，技能不负责从传感器推断。

## 6. 复用价值

- 任何「图上人群多出口分流 / 最优分配」问题可直接复用：商场、地铁站、体育馆、展馆应急疏散；
- 与业务解耦（只吃 JSON 吐 JSON），可嵌到调度系统、数字孪生、演练平台；
- 主仓 DEMO（C.A.S.S.I.E.）即用同一套算法端到端演示，可作为「算法 → 产品」的参考实现。

## 7. 测试

```bash
pytest tests/test_skill.py -q
```
覆盖：低风险场景（字段完整、main 利用率在合理区间）、高风险场景（level=high、main ≤1.2）、事件文件输入。
