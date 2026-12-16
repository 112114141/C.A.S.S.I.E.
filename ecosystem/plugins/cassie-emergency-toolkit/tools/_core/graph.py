"""6.2 路线规划：全楼层统一图 + 多源 Dijkstra（graph.py）。

边代价 = length_m × (1 + congestion_factor) × danger_penalty
congestion_factor = current_flow / capacity ≈ crowd_scale × (BASE_DEMAND / capacity)
danger_penalty：任一端点在危险区(d<R) → ×10；边中点距 hazard < R/2 → 不可通行(inf)
对每个区域运行一次 Dijkstra（源=区域锚点最近节点），输出通往各出口路径。
"""
from __future__ import annotations

import heapq
import math
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from .threat_model import compute_threat
from .venue import Edge, Node, Venue, euclidean, nearest_node, node_dist_to_point

WALK_SPEED_MPS = 1.2
BASE_DEMAND = 150.0


def _dist_to_hazard(node: Node, hazard: dict) -> float:
    floor = int(hazard.get("floor", hazard.get("level", 1)))
    return node_dist_to_point(node, floor, (float(hazard["x"]), float(hazard["y"])))


def build_adjacency(venue: Venue) -> Dict[str, List[Tuple[str, Edge]]]:
    adj: Dict[str, List[Tuple[str, Edge]]] = {nid: [] for nid in venue.nodes}
    for e in venue.edges:
        if e.frm in adj:
            adj[e.frm].append((e.to, e))
        if e.to in adj:
            adj[e.to].append((e.frm, e))
    return adj


def edge_cost(edge: Edge, venue: Venue, hazard: Optional[dict], radius: Optional[float],
              crowd_scale: float) -> float:
    congestion = crowd_scale * (BASE_DEMAND / edge.capacity) if edge.capacity > 0 else 0.0
    cost = edge.length_m * (1.0 + congestion)
    if hazard is not None and radius is not None:
        a = venue.nodes.get(edge.frm)
        b = venue.nodes.get(edge.to)
        if a is not None and b is not None:
            if _dist_to_hazard(a, hazard) < radius or _dist_to_hazard(b, hazard) < radius:
                cost *= 10.0
            floor = int(hazard.get("floor", hazard.get("level", 1)))
            if a.floor == floor and b.floor == floor:
                mid = ((a.x + b.x) / 2.0, (a.y + b.y) / 2.0)
                dm = euclidean(mid, (float(hazard["x"]), float(hazard["y"])))
            else:
                dm = float("inf")
            if dm < radius / 2.0:
                return float("inf")
    return cost


def dijkstra(adj: Dict[str, List[Tuple[str, Edge]]], source: str,
             cost_fn: Callable[[Edge], float]) -> Tuple[Dict[str, float], Dict[str, Optional[str]]]:
    dist: Dict[str, float] = {source: 0.0}
    prev: Dict[str, Optional[str]] = {source: None}
    pq: List[Tuple[float, str]] = [(0.0, source)]
    visited = set()
    while pq:
        d, u = heapq.heappop(pq)
        if u in visited:
            continue
        visited.add(u)
        for v, edge in adj.get(u, []):
            c = cost_fn(edge)
            if not math.isfinite(c):
                continue
            nd = d + c
            if nd < dist.get(v, float("inf")):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))
    return dist, prev


def _reconstruct(prev: Dict[str, Optional[str]], target: str) -> List[str]:
    path: List[str] = []
    cur: Optional[str] = target
    while cur is not None:
        path.append(cur)
        cur = prev.get(cur)
    path.reverse()
    return path


def compute_routes(venue: Venue, hazard: Optional[dict] = None,
                   crowd_scale: float = 1.0,
                   floors: Optional[Sequence[int]] = None) -> Dict[str, dict]:
    adj = build_adjacency(venue)
    radius: Optional[float] = None
    if hazard is not None:
        radius = hazard.get("radius")
        if radius is None:
            radius = compute_threat(hazard, venue)["radius"]
            hazard = {**hazard, "radius": radius}
        radius = float(radius)

    exits = venue.exits()
    results: Dict[str, dict] = {}
    for area in venue.areas:
        if floors is not None and area.floor not in floors:
            continue
        src = nearest_node(venue, area.floor, area.anchor)
        if src is None:
            continue

        def cost_fn(e: Edge, h=hazard, r=radius) -> float:
            return edge_cost(e, venue, h, r, crowd_scale)

        dist, prev = dijkstra(adj, src.id, cost_fn)
        routes = []
        for ex in exits:
            if ex.id in dist and math.isfinite(dist[ex.id]):
                c = dist[ex.id]
                routes.append({
                    "exit_id": ex.id,
                    "path": _reconstruct(prev, ex.id),
                    "cost": c,
                    "time_min": c / WALK_SPEED_MPS / 60.0,
                })
        routes.sort(key=lambda r: (r["time_min"], r["cost"]))
        results[area.id] = {
            "area_id": area.id,
            "floor": area.floor,
            "source_node": src.id,
            "people": area.people,
            "routes": routes,
        }
    return results
