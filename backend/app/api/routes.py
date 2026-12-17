"""API 路由：场景与算法（Day2）。

契约见规格 5.3；算法端点用于验证 6.1/6.2/6.3/6.4/6.5 落地（输入变化→结果变化）。
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..core.graph import compute_routes
from ..core.risk_rules import evaluate_risk
from ..core.split_flow import build_plans
from ..core.threat_model import compute_threat
from ..core.venue import load_venue, summary

router = APIRouter()


class HazardIn(BaseModel):
    floor: int = 1
    x: float
    y: float
    type: str = "fire"
    severity: float = 0.5
    development_speed: float = 0.2
    t: Optional[float] = None
    r0: Optional[float] = None


class RiskIn(BaseModel):
    severity: float
    crowd_density_norm: float
    exposed_ratio: float
    nearest_exit_dist_norm: float
    crowd_density: Optional[float] = None
    nearest_exit_dist_m: Optional[float] = None
    map_ok: bool = True
    people_ok: bool = True
    hazard_ok: bool = True


class PlanIn(BaseModel):
    hazard: Optional[HazardIn] = None
    crowd_scale: float = 1.0
    floors: Optional[list[int]] = None   # 受影响楼层；None=整栋


@router.get("/api/demo/venues")
def venues():
    v = load_venue()
    return [summary(v)]


@router.get("/api/demo/venue/{venue_id}")
def venue_detail(venue_id: str):
    v = load_venue()
    if venue_id != v.id:
        raise HTTPException(status_code=404, detail="venue not found")
    return {"id": v.id, "name": v.name, "size_m": v.size_m, "floors": v.floors}


@router.get("/api/demo/examples")
def examples():
    return {
        "low_risk": {"name": "场景A 1F合教二火灾（低风险·自动下发）", "floor": 1, "type": "fire",
                     "location": {"x": 8.75, "y": 9.5}, "severity": 0.35,
                     "crowd_scale": 1.0, "development_speed": 0.2, "floors": [1, 2]},
        "high_risk": {"name": "场景B 2F现代管理实验中心机房火灾（高风险）", "floor": 2, "type": "fire",
                      "location": {"x": 23.7, "y": 19.0}, "severity": 0.85,
                      "crowd_scale": 1.4, "development_speed": 0.7, "floors": [2, 3]},
    }


@router.post("/api/algo/threat")
def algo_threat(h: HazardIn):
    v = load_venue()
    return compute_threat(h.model_dump(), v)


@router.post("/api/algo/risk")
def algo_risk(r: RiskIn):
    kw = {}
    if r.crowd_density is not None:
        kw["crowd_density"] = r.crowd_density
    if r.nearest_exit_dist_m is not None:
        kw["nearest_exit_dist_m"] = r.nearest_exit_dist_m
    return evaluate_risk(r.severity, r.crowd_density_norm, r.exposed_ratio,
                         r.nearest_exit_dist_norm, map_ok=r.map_ok, people_ok=r.people_ok,
                         hazard_ok=r.hazard_ok, hazard_type=getattr(r, "hazard_type", None), **kw)


@router.post("/api/algo/routes")
def algo_routes(p: PlanIn):
    v = load_venue()
    hazard = p.hazard.model_dump() if p.hazard else None
    return compute_routes(v, hazard, p.crowd_scale, p.floors)


@router.post("/api/algo/plans")
def algo_plans(p: PlanIn):
    v = load_venue()
    hazard = p.hazard.model_dump() if p.hazard else None
    return build_plans(v, hazard, p.crowd_scale, p.floors)


class RealtimeIn(PlanIn):
    duration_min: Optional[float] = None
    step_s: int = 30


@router.post("/api/algo/realtime")
def algo_realtime(p: RealtimeIn):
    """时间推进的人流仿真：出口限流、排队、利用率>0.9 时动态再分配（人数守恒）。"""
    from ..core.realtime import simulate

    v = load_venue()
    hazard = p.hazard.model_dump() if p.hazard else None
    return simulate(v, hazard, p.crowd_scale, p.floors, p.duration_min, max(5, int(p.step_s)))
