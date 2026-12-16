"""6.1 威胁评估模型（threat_model.py）。

R = R0 × (0.5 + s) × (1 + 0.3 × v × t)   R0 基准 8m（火灾），t 固定 5 分钟
受影响节点：欧氏距离 d < R（跨层视为不可达，d=inf）
区域比例 ratio = clamp(1 - d_a / R, 0, 1)
暴露人数 Σ(area.people × ratio)
"""
from __future__ import annotations

from typing import Optional

from .venue import Venue, clamp01, euclidean, node_dist_to_point

DEFAULT_R0 = 8.0
DEFAULT_T = 5.0


def severity_level(s: float) -> str:
    s = clamp01(s)
    if s >= 0.75:
        return "high"
    if s >= 0.45:
        return "medium"
    return "low"


def compute_threat(hazard: dict, venue: Venue, r0: Optional[float] = None,
                   t: Optional[float] = None, crowd_scale: float = 1.0) -> dict:
    htype = hazard.get("type", "fire")
    if r0 is None:
        r0 = hazard.get("r0")
    if r0 is None:
        r0 = DEFAULT_R0
    r0 = float(r0)
    if t is None:
        t = hazard.get("t")
    if t is None:
        t = DEFAULT_T
    t = float(t)

    s = clamp01(hazard.get("severity", 0.0))
    v = clamp01(hazard.get("development_speed", 0.0))
    radius = r0 * (0.5 + s) * (1 + 0.3 * v * t)

    floor = int(hazard.get("floor", hazard.get("level", 1)))
    pt = (float(hazard["x"]), float(hazard["y"]))

    affected = []
    for n in venue.nodes.values():
        if node_dist_to_point(n, floor, pt) < radius:
            affected.append(n.id)

    exposed = 0.0
    for a in venue.areas:
        if a.floor == floor and radius > 0:
            da = euclidean(a.anchor, pt)
            ratio = clamp01(1.0 - da / radius)
        else:
            ratio = 0.0
        exposed += a.people * ratio
    exposed *= crowd_scale

    return {
        "radius": radius,
        "affected_nodes": affected,
        "exposed_people": exposed,
        "severity_level": severity_level(s),
    }
