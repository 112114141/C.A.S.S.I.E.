"""演练接口（规格 7.5）：POST /api/drills {rounds: 3}。

返回每一轮的人流分布与最大出口利用率、演进日志、演进后复跑结果与对比。
不产生事件、不写 L0/L1 记忆（演练是参数实验，不是真实处置）。
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..core import drills
from ..core.venue import DATA_DIR as VENUE_DIR

router = APIRouter()


class DrillIn(BaseModel):
    venue_id: str = "venue_school"
    rounds: int = Field(3, ge=1, le=6, description="演练轮数（1–6）")
    type: str = "fire"
    floor: int = 1
    x: float = 8.75
    y: float = 9.5
    severity: float = 0.8
    crowd_scale: float = 1.0
    development_speed: float = 0.3
    floors: Optional[list[int]] = None


@router.post("/api/drills")
def run_drill(body: DrillIn):
    if not (VENUE_DIR / f"{body.venue_id}.json").exists():
        raise HTTPException(status_code=404, detail=f"venue {body.venue_id} not found")
    if body.type not in ("fire", "panic", "gas", "explosion", "chemical"):
        raise HTTPException(status_code=400, detail=f"unsupported type {body.type}")
    payload = {"floor": body.floor, "x": body.x, "y": body.y, "type": body.type,
               "severity": body.severity, "crowd_scale": body.crowd_scale,
               "development_speed": body.development_speed,
               "floors": body.floors}
    result = drills.run_drill(payload, rounds=body.rounds)
    result["request"] = body.model_dump()
    return result