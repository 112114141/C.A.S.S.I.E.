"""事件 API（规格 5.3 / 5.6）：触发、SSE 轨迹、结果、确认、日志、历史、状态。"""
from __future__ import annotations

import asyncio
import json
from typing import Optional

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..core import memory, orchestrator
from ..core.venue import DATA_DIR as VENUE_DIR, load_venue

router = APIRouter()

TERMINAL = {"dispatched", "rejected", "expired", "error"}


class EventIn(BaseModel):
    venue_id: str = "venue_school"
    type: str = Field("fire", description="fire / panic / gas / explosion / chemical")
    floor: int = 1
    x: float
    y: float
    severity: float = 0.5
    crowd_scale: float = 1.0
    development_speed: float = 0.2
    floors: Optional[list[int]] = None   # 受影响楼层；缺省=本层±1


class ConfirmIn(BaseModel):
    action: str = Field(..., description="approve / choose_alt / reject")
    operator: str = "值班员"
    plan_id: Optional[str] = None
    reason: Optional[str] = None


@router.post("/api/events")
def create_event(body: EventIn):
    # 入参校验：未知场所返回 404，未知灾种/越界楼层/越界坐标返回 400（避免脏事件污染历史与审计）
    if not (VENUE_DIR / f"{body.venue_id}.json").exists():
        raise HTTPException(status_code=404, detail=f"venue {body.venue_id} not found")
    if body.type not in orchestrator.TYPE_CN:
        raise HTTPException(status_code=400,
                            detail=f"unsupported type {body.type}; allowed={sorted(orchestrator.TYPE_CN)}")
    venue = load_venue()
    floors_n = len(venue.floors)
    if not 1 <= body.floor <= floors_n:
        raise HTTPException(status_code=400, detail=f"floor out of range 1..{floors_n}")
    w, h = venue.size_m["w"], venue.size_m["h"]
    if not (0.0 <= body.x <= w and 0.0 <= body.y <= h):
        raise HTTPException(status_code=400,
                            detail=f"location out of venue bounds 0..{w} x 0..{h}")
    # 数值范围校验（规格 §13：负数人流 / 超大严重度必须 400，不进入编排）
    if not (0.0 <= body.severity <= 1.0):
        raise HTTPException(status_code=400, detail="severity must be within 0..1")
    if not (0.0 <= body.crowd_scale <= 10.0):
        raise HTTPException(status_code=400, detail="crowd_scale must be within 0..10")
    if not (0.0 <= body.development_speed <= 1.0):
        raise HTTPException(status_code=400, detail="development_speed must be within 0..1")
    payload = body.model_dump()
    payload["floors"] = body.floors or orchestrator._window(body.floor)
    ev = orchestrator.create_event(payload)
    return {"event_id": ev.id, "state": ev.state, "sse": f"/api/events/{ev.id}/stream"}


@router.get("/api/events")
def list_events(limit: int = 20):
    return orchestrator.list_events(limit)


@router.get("/api/events/{event_id}")
def event_detail(event_id: str):
    ev = orchestrator.get_event(event_id)
    if ev is None:
        raise HTTPException(status_code=404, detail="event not found")
    snap = ev.snapshot()
    out = {"event_id": ev.id, "state": ev.state, "created_at": ev.created_at,
           "input": snap["input"], "steps": len(snap["steps"])}
    if ev.result:
        out.update({k: ev.result[k] for k in ("threat", "plans", "risk", "realtime", "broadcast",
                                              "decision", "engine")
                    if k in ev.result})
    out["agent_messages"] = snap.get("agent_messages", [])
    out["audit"] = memory.list_audit(ev.id)
    return out


@router.get("/api/events/{event_id}/stream")
async def stream(event_id: str, follow: int = 1):
    ev = orchestrator.get_event(event_id)
    if ev is None:
        raise HTTPException(status_code=404, detail="event not found")

    async def gen():
        idx = 0
        while True:
            with ev.lock:
                pending = ev.steps[idx:]
                state = ev.state
                total = len(ev.steps)
            for s in pending:
                yield f"data: {json.dumps(s, ensure_ascii=False)}\n\n"
                idx += 1
            if not follow:
                return
            if state in TERMINAL and idx >= total:
                yield ("data: " + json.dumps(
                    {"step": idx, "agent": "CDM", "action": "done", "state": state,
                     "ts": orchestrator.now_iso()}, ensure_ascii=False) + "\n\n")
                return
            await asyncio.sleep(0.1)

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.post("/api/events/{event_id}/confirm")
def confirm(event_id: str, body: ConfirmIn):
    ev = orchestrator.get_event(event_id)
    if ev is None:
        raise HTTPException(status_code=404, detail="event not found")
    if body.action not in ("approve", "choose_alt", "reject"):
        raise HTTPException(status_code=400, detail="action must be approve/choose_alt/reject")
    if ev.state != "awaiting_confirm":
        raise HTTPException(status_code=409, detail=f"event state is {ev.state}, not awaiting_confirm")
    ev.confirm_action = body.action
    ev.confirm_payload = {"operator": body.operator, "plan_id": body.plan_id,
                          "reason": body.reason}
    memory.add_audit(ev.id, body.action, body.operator, body.plan_id, body.reason,
                     orchestrator.now_iso())
    ev.confirm.set()
    return {"event_id": ev.id, "accepted": True, "action": body.action,
            "operator": body.operator, "ts": orchestrator.now_iso()}


@router.get("/api/events/{event_id}/logs")
def event_logs(event_id: str):
    ev = orchestrator.get_event(event_id)
    if ev is None:
        raise HTTPException(status_code=404, detail="event not found")
    return {"event_id": event_id, "state": ev.state,
            "steps": memory.list_raw(event_id), "audit": memory.list_audit(event_id)}


@router.get("/api/history")
def history(limit: int = 20):
    items = memory.list_history(limit)
    cards = []
    for it in items:
        prof = it.get("profile") or {}
        cards.append({
            "event_id": it["event_id"], "type": it["type"], "floor": it["floor"],
            "severity": it["severity"], "risk_level": it["risk_level"],
            "people": it["people"], "max_util": round(it["max_util"] or 0, 3),
            "est_time": round(it["est_time"] or 0, 2), "created_at": it["created_at"],
            "reference": (f"历史参照：{it['created_at'][:16]} {it['floor']}层{it['type']}，"
                          f"最大出口利用率 {it['max_util']:.2f}，疏散 {it['est_time']:.1f} 分钟"),
            "profile": {"events": prof.get("events"), "max_util": prof.get("max_util"),
                        "avg_time": round(prof.get("avg_time") or 0, 2),
                        "top_congested_exit": prof.get("top_congested_exit")},
        })
    return cards


@router.get("/api/status")
def status():
    st = orchestrator.get_status()
    active = [e for e in orchestrator.EVENTS.values()
              if e.state in ("running", "awaiting_confirm")]
    return {**st, "active_events": len(active),
            "awaiting_confirm": sum(1 for e in active if e.state == "awaiting_confirm")}