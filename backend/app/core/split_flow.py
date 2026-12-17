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
                floors: Optional[Sequence[int]] = None,
                capacity_factor: Optional[Dict[str, float]] = None,
                split_weight: Optional[Dict[str, float]] = None) -> dict:
    """分流方案。

    capacity_factor / split_weight 是"自演进参数"（规格 7.5）：
    - capacity_factor[eid] < 1：对该出口容量做保守化估计（-5% 记 0.95）；
    - split_weight[eid] > 0：分流时给该出口加权（+1 记等效容量 +10%），
      让转移更倾向把它当作泄压目标，避免每次都往同一个出口堆。
    两个参数都直接进入 exits 有效容量，因此利用率与方案数值真实随之变化。
    """
    # 出口层（1F）本层人员必须参与出口负载分配：上层人员经楼梯汇入后，
    # 与出口层本层人员共用同一批安全出口（"上一层下楼，下一层人会变多"）。
    floors_eff = floors
    if floors is not None:
        exit_floors = {n.floor for n in venue.exits()}
        floors_eff = sorted(set(int(f) for f in floors) | exit_floors)
    routes = compute_routes(venue, hazard, crowd_scale, floors_eff)
    people = _people_by_area(venue, crowd_scale)
    cap_factor = capacity_factor or {}
    weights = split_weight or {}
    raw_caps = {n.id: (n.capacity_per_min if n.capacity_per_min else 120.0) for n in venue.exits()}
    exits = {eid: raw_caps[eid] * cap_factor.get(eid, 1.0) * (1.0 + 0.1 * weights.get(eid, 0.0))
             for eid in raw_caps}

    # 1) 初始：每个区域按最短时间出口分配
    assignment: Dict[str, str] = {}
    for aid, info in routes.items():
        if info["routes"]:
            assignment[aid] = info["routes"][0]["exit_id"]
    initial = _metrics(venue, routes, assignment, people, exits)
    assignment = dict(initial["assignment"])

    # 2) 迭代转移（≤10 轮，每轮转移“区域组”：把最高利用率出口超载的人成组搬走）
    # 单区域/轮在 823 人压 80 人·min⁻¹ 南门时 10 轮远远不够（util 仍 2.16）；
    # 规格原文是“区域组转移”，故按轮批量搬，直到该出口回落到 target 或无可搬区域。
    assigned: Dict[str, float] = {eid: 0.0 for eid in exits}
    for aid, eid in assignment.items():
        assigned[eid] = assigned.get(eid, 0.0) + people[aid]

    for _ in range(MAX_ROUNDS):
        m = _metrics(venue, routes, assignment, people, exits)
        if m["max_utilization"] <= MAX_UTIL_TARGET:
            break
        e_hi = max(m["exit_utilization"], key=lambda k: m["exit_utilization"][k])
        util_hi = m["exit_utilization"][e_hi]
        horizon = max(m["est_total_time_min"], 0.5)
        target_people = MAX_UTIL_TARGET * exits[e_hi] * horizon
        lower = {k: v for k, v in m["exit_utilization"].items()
                 if k != e_hi and v < util_hi and exits[k] > 0}
        if not lower:
            break
        cands = []
        for aid, eid in assignment.items():
            if eid != e_hi or people[aid] <= 0:
                continue
            cur = next((x for x in routes[aid]["routes"] if x["exit_id"] == e_hi), None)
            for cand in lower:
                alt = next((x for x in routes[aid]["routes"] if x["exit_id"] == cand), None)
                if alt is None:
                    continue
                delta = alt["time_min"] - (cur["time_min"] if cur else 0.0)
                cands.append((round(delta, 6), lower[cand], aid, cand))
        if not cands:
            break
        cands.sort()
        moved_any = False
        moved_ids: set = set()
        for _, _, aid, cand in cands:
            if assigned[e_hi] <= target_people:
                break
            if aid in moved_ids:          # 同一区域本轮只搬一次，否则账目与 assignment 不一致
                continue
            cand_cap = MAX_UTIL_TARGET * exits[cand] * horizon
            if assigned.get(cand, 0.0) + people[aid] > cand_cap:
                continue                  # 目标出口本轮也到上限，留给下一轮换出口
            assignment[aid] = cand
            assigned[e_hi] -= people[aid]
            assigned[cand] = assigned.get(cand, 0.0) + people[aid]
            moved_ids.add(aid)
            moved_any = True
        if not moved_any:
            break

    # 保底：容量>0 的出口不能一个都不走人——从未分配出口里挑“同一区域可达该出口且人最少”的区域划过去
    used: set = set()
    for eid in exits:
        if exits[eid] <= 0 or assigned.get(eid, 0.0) > 0:
            continue
        cands = [aid for aid, cur in assignment.items()
                 if cur != eid and aid not in used and people.get(aid, 0) > 0
                 and any(r["exit_id"] == eid for r in routes[aid]["routes"])]
        if not cands:
            continue
        aid = min(cands, key=lambda a: people[a])
        assignment[aid] = eid
        used.add(aid)
        print(f"[split_flow] 保底：{aid} -> {eid}（{people[aid]:.0f} 人）", flush=True)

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
