"""生成多楼层 venue_school.json 的「简化占位」版本。

用途：图纸到位前，按 5.4.2 结构生成 N 层可切换的立体占位场景（数据驱动，禁止写死模型）。
图纸到位后按 5.4.1 管道重新解析替换（本脚本可保留为占位/回归用）。

运行： python gen_placeholder_venue.py
"""
import json
from pathlib import Path

N_FLOORS = 12
W, H = 60, 40
HEIGHT = 4.2
WALL = 3.0

floors = []
for lv in range(1, N_FLOORS + 1):
    nodes = [
        {"id": f"{lv}_corridor_c", "x": 30, "y": 20, "type": "corridor"},
        {"id": f"{lv}_stair_w", "x": 15, "y": 20, "type": "stair", "to_level": (lv - 1) if lv > 1 else None},
        {"id": f"{lv}_stair_e", "x": 45, "y": 20, "type": "stair", "to_level": (lv + 1) if lv < N_FLOORS else None},
    ]
    edges = [
        {"from": f"{lv}_corridor_c", "to": f"{lv}_stair_w", "length_m": 15, "width_m": 2.4, "capacity": 150},
        {"from": f"{lv}_corridor_c", "to": f"{lv}_stair_e", "length_m": 15, "width_m": 2.4, "capacity": 150},
    ]
    if lv == 1:
        nodes.append({"id": "1_exit_main", "x": 60, "y": 20, "type": "exit", "capacity_per_min": 120})
        nodes.append({"id": "1_exit_side", "x": 2, "y": 20, "type": "exit", "capacity_per_min": 90})
        edges.append({"from": "1_stair_e", "to": "1_exit_main", "length_m": 15, "width_m": 2.4, "capacity": 120})
        edges.append({"from": "1_stair_w", "to": "1_exit_side", "length_m": 13, "width_m": 2.0, "capacity": 90})

    # 跨层楼梯竖向连接
    for side in ("w", "e"):
        if lv < N_FLOORS:
            edges.append({
                "from": f"{lv}_stair_{side}", "to": f"{lv + 1}_stair_{side}",
                "length_m": HEIGHT, "width_m": 2.0, "capacity": 120, "cross_floor": True,
            })

    areas = [
        {"id": f"{lv}_room_a", "name": f"{lv}01教室", "type": "classroom", "people": 45, "anchor": {"x": 15, "y": 10}},
        {"id": f"{lv}_room_b", "name": f"{lv}02教室", "type": "classroom", "people": 50, "anchor": {"x": 45, "y": 10}},
        {"id": f"{lv}_corridor_area", "name": f"{lv}层走廊", "type": "corridor", "people": 20, "anchor": {"x": 30, "y": 20}},
    ]
    if lv % 3 == 0:
        areas.append({"id": f"{lv}_lab", "name": f"{lv}03实验室", "type": "lab", "people": 30, "anchor": {"x": 30, "y": 35}})

    floors.append({
        "level": lv,
        "name": f"{lv}层",
        "height_m": HEIGHT,
        "size_m": {"w": W, "h": H},
        "wall_height_m": WALL,
        "simplified": True,
        "nodes": nodes,
        "edges": edges,
        "areas": areas,
        "hazards": [],
    })

venue = {
    "id": "venue_school",
    "name": "应急管理大学致远楼",
    "note": "简化占位数据（simplified=true），图纸到位后按 5.4.1 管道重新解析替换；场景数据驱动，禁止写死模型。",
    "size_m": {"w": W, "h": H},
    "floors": floors,
}

out = Path(__file__).with_name("venue_school.json")
out.write_text(json.dumps(venue, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"wrote {out} floors={len(floors)}")
