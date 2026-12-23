# CASSIE 权威数值表（自动生成，勿手改）

> 生成脚本：`scripts/gen_reference_numbers.py`　｜　代码提交：`57b50bf`

> 所有对外文档引用的演示数值以本表为准；数值由当前代码实跑得出，换算法后请重新生成。


## 1. 场所规模（venue_school.json 实际汇总）

| 楼层 | 节点 | 边 | 区域 | 在楼人数 |
| --- | --- | --- | --- | --- |
| 12 层 | 500 | 527 | 204 | **4771** |

## 2. 两个预设场景（App 按钮真实参数）

| 场景 | 楼层窗口人数 | 初始最大出口利用率 | 主方案 | 备选1 | 备选2 | 预计总时长 | 风险等级 | 风险分 | 危险半径 | 暴露人数 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 场景A · 1F 合教二火灾（低风险·自动下发） | 1425 | 1.012 | **0.654** | 2.343 | 0.548 | 4.82 min | low | 0.312 | 8.84 m | 81.5 |
| 场景B · 2F 机房火灾（高风险·人工确认） | 940 | 1.547 | **0.816** | 1.090 | 1.182 | 8.96 min | high | 0.521 | 22.14 m | 157.1 |

## 3. 五类灾种危险半径（同一位置 1F(8.75,9.5)、severity=0.5、默认发展速度）

| 灾种 | hazard_type | 危险半径 | 受影响节点 | 暴露人数 |
| --- | --- | --- | --- | --- |
| 火灾 | fire | 10.40 m | 6 | 90.7 |
| 有毒气体泄漏 | gas | 34.32 m | 38 | 396.2 |
| 爆炸 | explosion | 14.00 m | 10 | 166.0 |
| 化学品泄漏 | chemical | 30.40 m | 34 | 358.7 |
| 踩踏/人群恐慌 | panic | 0.00 m | 0 | 528.6 |

## 4. 机器可读快照（JSON）

```json
{
  "venue": {
    "floors": 12,
    "nodes": 500,
    "edges": 527,
    "areas": 204,
    "people": 4771
  },
  "scenarios": {
    "A": {
      "desc": "场景A · 1F 合教二火灾（低风险·自动下发）",
      "payload": {
        "floor": 1,
        "type": "fire",
        "x": 8.75,
        "y": 9.5,
        "severity": 0.35,
        "crowd_scale": 1.0,
        "development_speed": 0.2,
        "floors": [
          1,
          2
        ]
      },
      "people": 1425,
      "flow": {
        "initial_max_utilization": 1.012,
        "main_max_utilization": 0.654,
        "alt1": 2.343,
        "alt2": 0.548,
        "est_total_time_min": 4.82,
        "exit_utilization": {
          "exit_north": 0.504,
          "exit_main_south": 0.002,
          "exit_east": 0.654,
          "exit_south": 0.01
        }
      },
      "risk": {
        "level": "low",
        "score": 0.312,
        "hazard_type": "fire",
        "confidence": 1.0,
        "confidence_pct": 100,
        "nearest_exit_m": 19.7,
        "rules": [],
        "crowd_density": 0.34
      },
      "threat": {
        "radius": 8.84,
        "affected_nodes": 5,
        "exposed_people": 81.5,
        "hazard_type": "fire",
        "profile": "grow",
        "r0": 8.0
      }
    },
    "B": {
      "desc": "场景B · 2F 机房火灾（高风险·人工确认）",
      "payload": {
        "floor": 2,
        "type": "fire",
        "x": 23.7,
        "y": 19.0,
        "severity": 0.85,
        "crowd_scale": 1.4,
        "development_speed": 0.7,
        "floors": [
          2,
          3
        ]
      },
      "people": 940,
      "flow": {
        "initial_max_utilization": 1.547,
        "main_max_utilization": 0.816,
        "alt1": 1.09,
        "alt2": 1.182,
        "est_total_time_min": 8.96,
        "exit_utilization": {
          "exit_north": 0.371,
          "exit_main_south": 0.002,
          "exit_east": 0.816,
          "exit_south": 0.008
        }
      },
      "risk": {
        "level": "high",
        "score": 0.521,
        "hazard_type": "fire",
        "confidence": 1.0,
        "confidence_pct": 100,
        "nearest_exit_m": 9.0,
        "rules": [
          "hazard_near_exit<15m"
        ],
        "crowd_density": 0.22
      },
      "threat": {
        "radius": 22.14,
        "affected_nodes": 36,
        "exposed_people": 157.1,
        "hazard_type": "fire",
        "profile": "grow",
        "r0": 8.0
      }
    }
  }
}
```

