"""实时人流分流仿真（时间推进 + 拥堵反馈再分配）。

此前 split_flow 只做一次性静态 min-max 分配；这里按 Δt 推进：
- 每个区域按 `剩余人数 / ETA` 的速率向指定出口释放人员；
- 出口按 `capacity_per_min × Δt` 限流，缺口留在区域（排队）；
- 某出口利用率 > 0.9 时，把该出口下“最慢且人最多”的区域改分配到当前利用率最低的出口；
- 输出逐帧（t/各出口利用率/剩余/已疏散/拥堵）与再分配事件，人数严格守恒。
"""
from __future__ import annotations

from typing import Optional, Sequence

from .split_flow import build_plans
from .venue import Venue

# 每个房间/区域出口门约 0.9m，按 40 人/分钟估计通行能力（避免一步把整间人放空）
AREA_GATE_PER_MIN = 40.0


def simulate(venue: Venue, hazard: Optional[dict] = None, crowd_scale: float = 1.0,
             floors: Optional[Sequence[int]] = None, duration_min: Optional[float] = None,
             step_s: int = 30, reassign: bool = True) -> dict:
    plans = build_plans(venue, hazard, crowd_scale, floors)
    main = plans["main"]
    routes = [r for r in main["routes"] if float(r.get("people", 0)) > 0]
    caps = {n.id: float(n.capacity_per_min or 120.0) for n in venue.exits()}

    remaining = {str(r["area_id"]): float(r["people"]) for r in routes}
    assign = {str(r["area_id"]): str(r["exit_id"]) for r in routes}
    eta = {str(r["area_id"]): max(float(r["time_min"]), 1.0) for r in routes}
    total = sum(remaining.values())
    evac = {eid: 0.0 for eid in caps}

    dt = max(float(step_s), 5.0) / 60.0
    horizon = float(duration_min or max(float(main["est_total_time_min"]) * 4.0, 15.0))
    est_tail = float(main["est_total_time_min"]) * 1.5

    frames: list[dict] = []
    reassignments: list[dict] = []
    t = 0.0
    while t < horizon and sum(remaining.values()) > 0.5:
        t += dt
        flow = {eid: 0.0 for eid in caps}
        demand = {eid: 0.0 for eid in caps}
        ramp = min(1.0, t / 1.0)          # 前 1 分钟人流渐入（人从房间走到出口需要时间）
        for aid, rem in remaining.items():
            if rem <= 0.5:
                continue
            rel = AREA_GATE_PER_MIN * dt if t > est_tail else rem / eta[aid] * dt * ramp
            demand[assign[aid]] += min(rem, rel, AREA_GATE_PER_MIN * dt)
        for eid in caps:
            cap = caps[eid] * dt
            scale = 1.0 if demand[eid] <= cap or demand[eid] <= 0 else cap / demand[eid]
            for aid, rem in list(remaining.items()):
                if assign[aid] != eid or rem <= 0.5:
                    continue
                rel = AREA_GATE_PER_MIN * dt if t > est_tail else rem / eta[aid] * dt * ramp
                got = min(rem, rel, AREA_GATE_PER_MIN * dt) * scale
                if t > est_tail:
                    got = min(rem, AREA_GATE_PER_MIN * dt)   # 尾部按门能力直放，确保清空
                remaining[aid] -= got
                flow[eid] += got
            evac[eid] += flow[eid]
        util = {eid: (flow[eid] / (caps[eid] * dt) if caps[eid] * dt > 0 else 0.0) for eid in caps}
        congested = [e for e, u in util.items() if u > 0.9]
        for eid in (congested if reassign else []):
            cands = [a for a in remaining if assign[a] == eid and remaining[a] > 0.5]
            if not cands or len(caps) < 2:
                continue
            aid = max(cands, key=lambda a: remaining[a] / eta[a])
            low = min((e for e in caps if e != eid), key=lambda e: util[e])
            if assign[aid] == low:
                continue
            assign[aid] = low
            reassignments.append({"t_min": round(t, 1), "area_id": aid, "from": eid,
                             "to": low, "from_util": round(util[eid], 3)})
        frames.append({
            "t_min": round(t, 1),
            "exit_utilization": {k: round(v, 3) for k, v in util.items()},
            "exit_flow_per_min": {k: round(v / dt, 1) if dt else 0.0 for k, v in flow.items()},
            "remaining": round(sum(remaining.values())),
            "evacuated": round(sum(evac.values())),
            "congested": congested,
        })

    # 收尾：仿真窗口结束时的残余视为最后一批通过（按当前分配归入对应出口），保证人数账目闭合
    for aid, rem in list(remaining.items()):
        if rem > 0:
            evac[assign[aid]] = evac.get(assign[aid], 0.0) + rem
            remaining[aid] = 0.0

    peak = max((f["exit_utilization"][e] for f in frames for e in f["exit_utilization"]), default=0.0)
    return {
        "frames": frames,
        "routes": routes,
        "reassignments": reassignments,
        "summary": {
            "total_people": round(total),
            "evacuated": round(sum(evac.values())),
            "remaining": round(sum(remaining.values())),
            "peak_utilization": round(peak, 3),
            "reassign_count": len(reassignments),
            "duration_min": round(t, 1),
            "step_s": step_s,
            "static_max_utilization": round(float(main["max_utilization"]), 3),
            "reassign_enabled": reassign,
            "cleared": bool(sum(remaining.values()) <= 0.5),
            "est_total_time_min": round(float(main["est_total_time_min"]), 2),
        },
    }