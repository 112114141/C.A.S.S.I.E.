# venue.json 数据模型

```jsonc
{
  "id": "venue_school", "name": "应急管理大学·致远楼",
  "size_m": {"w": 62.5, "h": 34.0},          // 每层平面尺寸（米），x→东、y→北
  "floors": [
    {
      "level": 1, "name": "1F", "height_m": 3.75,
      "detail_level": "detailed",             // detailed | same_as_4f | simplified
      "size_m": {"w": 62.5, "h": 34.0},
      "nodes": [
        {"id": "1F_exit_north", "type": "exit",  "x": 30, "y": 34, "capacity_per_min": 480},
        {"id": "1F_stair_west", "type": "stair", "x": 4,  "y": 17},
        {"id": "1F_door_101",   "type": "door",  "x": 12, "y": 28}
      ],
      "edges": [{"a": "1F_door_101", "b": "1F_stair_west", "length_m": 9.0}],
      "areas": [
        {"id": "1F_r101", "name": "报告厅", "type": "lecture",
         "people": 240, "box": {"x0": 8, "y0": 24, "x1": 22, "y1": 31}, "anchor": {"x": 15, "y": 27.5}}
      ],
      "hazards": []
    }
  ]
}
```

字段：`type`（room）∈ classroom/lecture/hall/lobby/meeting/lab/office/restroom/elevator/corridor/door_area/void；
节点 `type` ∈ door/stair/exit/elevator/corridor；`capacity_per_min` 仅出口必填。
