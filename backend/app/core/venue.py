"""场景数据模型与加载（规格 5.4）。

坐标单位：米。节点含所在楼层；楼梯节点用 to_level 与上下层连接。
"""
from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def clamp(x: float, lo: float, hi: float) -> float:
    return lo if x < lo else hi if x > hi else x


def clamp01(x: float) -> float:
    return clamp(float(x), 0.0, 1.0)


def euclidean(p: Tuple[float, float], q: Tuple[float, float]) -> float:
    return math.hypot(p[0] - q[0], p[1] - q[1])


@dataclass
class Node:
    id: str
    x: float
    y: float
    type: str
    floor: int
    to_level: Optional[int] = None
    capacity_per_min: Optional[float] = None


@dataclass
class Edge:
    frm: str
    to: str
    length_m: float
    width_m: float
    capacity: float
    cross_floor: bool = False


@dataclass
class Area:
    id: str
    name: str
    type: str
    people: int
    anchor: Tuple[float, float]
    floor: int


@dataclass
class Venue:
    id: str
    name: str
    nodes: Dict[str, Node]
    edges: List[Edge]
    areas: List[Area]
    floors: List[dict]
    size_m: dict

    def exits(self) -> List[Node]:
        return [n for n in self.nodes.values() if n.type == "exit"]


def load_venue(path: Optional[str] = None) -> Venue:
    p = Path(path) if path else (DATA_DIR / "venue_school.json")
    data = json.loads(p.read_text(encoding="utf-8"))
    nodes: Dict[str, Node] = {}
    edges: List[Edge] = []
    areas: List[Area] = []
    for fl in data.get("floors", []):
        lv = int(fl["level"])
        for n in fl.get("nodes", []):
            nodes[n["id"]] = Node(
                id=n["id"], x=float(n["x"]), y=float(n["y"]), type=n.get("type", "corridor"),
                floor=lv, to_level=n.get("to_level"), capacity_per_min=n.get("capacity_per_min"),
            )
        for e in fl.get("edges", []):
            edges.append(Edge(
                frm=e["from"], to=e["to"], length_m=float(e["length_m"]),
                width_m=float(e.get("width_m", 2.0)), capacity=float(e.get("capacity", 150)),
                cross_floor=bool(e.get("cross_floor", False)),
            ))
        for a in fl.get("areas", []):
            areas.append(Area(
                id=a["id"], name=a.get("name", ""), type=a.get("type", ""),
                people=int(a.get("people", 0)),
                anchor=(float(a["anchor"]["x"]), float(a["anchor"]["y"])), floor=lv,
            ))
    return Venue(
        id=data.get("id", "venue_school"), name=data.get("name", ""),
        nodes=nodes, edges=edges, areas=areas, floors=data.get("floors", []),
        size_m=data.get("size_m", {}),
    )


def summary(venue: Venue) -> dict:
    return {
        "id": venue.id,
        "name": venue.name,
        "floors": len(venue.floors),
        "size": venue.size_m,
        "areas": len(venue.areas),
        "exits": [{"id": e.id, "floor": e.floor, "capacity_per_min": e.capacity_per_min}
                  for e in venue.exits()],
    }


def nearest_node(venue: Venue, floor: int, point: Tuple[float, float]) -> Optional[Node]:
    best: Optional[Node] = None
    best_d = float("inf")
    for n in venue.nodes.values():
        if n.floor != floor:
            continue
        d = euclidean((n.x, n.y), point)
        if d < best_d:
            best_d = d
            best = n
    return best


def node_dist_to_point(node: Node, floor: int, point: Tuple[float, float]) -> float:
    if node.floor != floor:
        return float("inf")
    return euclidean((node.x, node.y), point)
