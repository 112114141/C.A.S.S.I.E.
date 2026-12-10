"""6.3 防踩踏分流（split_flow.py，核心创新）。

目标：最小化 max(出口利用率)，利用率 = 分配人数 / (出口容量_per_min × 预计疏散时间_分钟)
迭代转移 ≤10 轮；输出 main / alt1 / alt2。
"""
from __future__ import annotations

from typing import Dict, Optional, Sequence

from .graph import compute_routes
from .venue import Venue

MAX_UTIL_TARGET = 0.9
MAX_ROUNDS = 10


def _people_by_area(venue: Venue, crowd_scale: float) -> Dict[str, float]:
    return {a.id: a.people * crowd_scale for a in venue.areas}


def _metrics(venue: Venue, routes: Dict[str, dict], assignment: Dict[str, str],
             people: Dict[str, float], exits: Dict[str, float]) -> dict:
    assigned: Dict[str, float] = {eid: 0.0 for eid in exits}
    chosen: Dict[str, Optional[dict]] = {}
    for aid, eid in assignment.items():
        assigned[eid] = assigned.get(eid, 0.0) + people[aid]
        chosen[aid] = next((x for x in routes[aid]["routes"] if x["exit_id"] == eid), None)
    times = [chosen[aid]["time_min"] for aid in assignment if chosen[aid] is not None]
    est_total = max(times) if times else 0.0
    horizon = max(est_total, 0.5)
    util: Dict[str, float] = {}
    for eid, n in assigned.items():
        cap = exits[eid] * horizon
        util[eid] = (n / cap) if cap > 0 else float("inf")
    max_util = max(util.values()) if util else 0.0
    route_list = []
    for aid in assignment:
        r = chosen[aid]
        if r is None:
            continue
        route_list.append({
            "area_id": aid, "exit_id": r["exit_id"], "path": r["path"],
            "time_min": r["time_min"], "cost": r["cost"], "people": people[aid],
        })
    return {
        "assignment": dict(assignment),
        "routes": route_list,
        "exit_utilization": util,
        "assigned_people": assigned,
        "est_total_time_min": est_total,
        "max_utilization": max_util,
    }


def _slim(p: dict) -> dict:
    return {
        "routes": p["routes"],
        "exit_utilization": p["exit_utilization"],
        "est_total_time_min": p["est_total_time_min"],
        "max_utilization": p["max_utilization"],
        "assigned_people": p["assigned_people"],
    }


def build_plans(venue: Venue, hazard: Optional[dict] = None, crowd_scale: float = 1.0,
                floors: Optional[Sequence[int]] = None) -> dict:
    routes = compute_routes(venue, hazard, crowd_scale, floors)
    people = _people_by_area(venue, crowd_scale)
    exits = {n.id: (n.capacity_per_min if n.capacity_per_min else 120.0) for n in venue.exits()}

    # 1) 初始：每个区域按最短时间出口分配
    assignment: Dict[str, str] = {}
    for aid, info in routes.items():
        if info["routes"]:
            assignment[aid] = info["routes"][0]["exit_id"]
    initial = _metrics(venue, routes, assignment, people, exits)
    assignment = dict(initial["assignment"])

    # 2) 迭代转移
    for _ in range(MAX_ROUNDS):
        m = _metrics(venue, routes, assignment, people, exits)
        if m["max_utilization"] <= MAX_UTIL_TARGET:
            break
        e_hi = max(m["exit_utilization"], key=lambda k: m["exit_utilization"][k])
        best_aid = None
        best_target = None
        best_key = None
        for aid, eid in assignment.items():
            if eid != e_hi:
                continue
            cur = next((x for x in routes[aid]["routes"] if x["exit_id"] == e_hi), None)
            # 在“所有可达且利用率更低”的出口中选(时间增量, 目标利用率)最小者：
            # 避免最低出口不可达时整轮放弃，也避免等增量时反复搬同一区域、空出口轮不到
            for cand, cand_util in m["exit_utilization"].items():
                if cand == e_hi or cand_util >= m["exit_utilization"][e_hi]:
                    continue
                alt = next((x for x in routes[aid]["routes"] if x["exit_id"] == cand), None)
                if alt is None:
                    continue
                delta = alt["time_min"] - (cur["time_min"] if cur else 0.0)
                key = (round(delta, 6), cand_util)
                if best_key is None or key < best_key:
                    best_key = key
                    best_aid = aid
                    best_target = cand
        if best_aid is None:
            break
        assignment[best_aid] = best_target

    main = _metrics(venue, routes, assignment, people, exits)

    # 3) 备选1：每个区域强制用“第二近出口”
    a1: Dict[str, str] = {}
    for aid, info in routes.items():
        rs = info["routes"]
        if len(rs) >= 2:
            a1[aid] = rs[1]["exit_id"]
        elif rs:
            a1[aid] = rs[0]["exit_id"]
    alt1 = _metrics(venue, routes, a1, people, exits)

    # 4) 备选2：以最低最大利用率为目标（时间增加 ≤30%，否则退化为备选1）
    a2: Dict[str, str] = {}
    cur_load: Dict[str, float] = {eid: 0.0 for eid in exits}
    horizon_guess = max([info["routes"][0]["time_min"] for info in routes.values() if info["routes"]] or [0.5])
    horizon_guess = max(horizon_guess, 0.5)
    for aid in sorted(routes, key=lambda k: -people[k]):
        info = routes[aid]
        rs = info["routes"]
        if not rs:
            continue
        min_t = rs[0]["time_min"]
        best = None
        best_util = float("inf")
        for r in rs:
            if r["time_min"] > min_t * 1.3 + 1e-9:
                break
            eid = r["exit_id"]
            cap = exits[eid] * horizon_guess
            proj = (cur_load[eid] + people[aid]) / cap if cap > 0 else float("inf")
            if proj < best_util:
                best_util = proj
                best = eid
        if best is None:
            best = rs[0]["exit_id"]
        a2[aid] = best
        cur_load[best] += people[aid]
    alt2 = _metrics(venue, routes, a2, people, exits)
    if alt1["est_total_time_min"] > 0 and alt2["est_total_time_min"] > alt1["est_total_time_min"] * 1.3:
        alt2 = alt1

    return {
        "main": _slim(main),
        "alt1": _slim(alt1),
        "alt2": _slim(alt2),
        "initial_max_utilization": initial["max_utilization"],
    }
