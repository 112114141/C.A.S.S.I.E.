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

# 灾种参数化（此前 htype 取了却没用，所有灾种都套火灾公式）：
#   shape: grow=火灾式随时间增长 / grow_fast=气体扩散更快 / instant=爆炸瞬时冲击 / crowd=踩踏无空间半径
HAZARD_PROFILES = {
    "fire": {"r0": 8.0, "t": 5.0, "shape": "grow"},
    "panic": {"r0": 0.0, "t": 0.0, "shape": "crowd"},
    "gas": {"r0": 12.0, "t": 10.0, "shape": "grow_fast"},
    "explosion": {"r0": 14.0, "t": 0.0, "shape": "instant"},
    "chemical": {"r0": 16.0, "t": 15.0, "shape": "grow"},
}


def severity_level(s: float) -> str:
    s = clamp01(s)
    if s >= 0.75:
        return "high"
    if s >= 0.45:
        return "medium"
    return "low"


def compute_threat(hazard: dict, venue: Venue, r0: Optional[float] = None,
                   t: Optional[float] = None, crowd_scale: float = 1.0) -> dict:
    htype = str(hazard.get("type", "fire"))
    prof = HAZARD_PROFILES.get(htype, HAZARD_PROFILES["fire"])
    if r0 is None:
        r0 = hazard.get("r0")
    if r0 is None:
        r0 = prof["r0"] if prof["r0"] else DEFAULT_R0
    r0 = float(r0)
    if t is None:
        t = hazard.get("t")
    if t is None:
        t = prof["t"]
    t = float(t)

    s = clamp01(hazard.get("severity", 0.0))
    v = clamp01(hazard.get("development_speed", 0.0))
    shape = prof["shape"]
    if shape == "crowd":
        radius = 0.0                      # 踩踏没有空间危险半径，由密度/人流驱动
    elif shape == "instant":
        radius = r0 * (0.8 + 0.4 * s)     # 爆炸冲击：瞬时半径随严重度，不随 v*t 累积
    elif shape == "grow_fast":
        radius = r0 * (0.6 + s) * (1 + 0.8 * v * t)   # 气体扩散更快更远
    else:
        radius = r0 * (0.5 + s) * (1 + 0.3 * v * t)   # 火灾

    floor = int(hazard.get("floor", hazard.get("level", 1)))
    pt = (float(hazard["x"]), float(hazard["y"]))

    affected = []
    for n in venue.nodes.values():
        if node_dist_to_point(n, floor, pt) < radius:
            affected.append(n.id)

    exposed = 0.0
    if shape == "crowd":
        # 踩踏：本层按密度暴露，其它参与层按 0.3 折算（没有空间半径）
        for a in venue.areas:
            if a.floor == floor:
                exposed += a.people * 0.6
        exposed *= crowd_scale
    else:
        for a in venue.areas:
            if a.floor == floor and radius > 0:
                da = euclidean(a.anchor, pt)
                ratio = clamp01(1.0 - da / radius)
            else:
                ratio = 0.0
            exposed += a.people * ratio
        exposed *= crowd_scale

    return {
        "hazard_type": htype,
        "profile": shape,
        "r0": r0,
        "t_min": t,
        "radius": radius,
        "affected_nodes": affected,
        "exposed_people": exposed,
        "severity_level": severity_level(s),
    }
