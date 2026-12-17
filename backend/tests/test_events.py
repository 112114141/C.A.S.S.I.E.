"""Day4 事件链路测试：触发 → SSE 轨迹 → 结果 → 确认分支 → 广播 → 日志/历史/状态。"""
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.core import memory, orchestrator
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(memory, "DB_PATH", tmp_path / "mem.db")
    memory.init_db()
    monkeypatch.setattr(orchestrator, "STEP_DELAY", 0.01)
    with orchestrator._events_lock:
        orchestrator.EVENTS.clear()
    with orchestrator._status_lock:
        orchestrator._smh.update({"state": "standby", "since": orchestrator.now_iso()})
    yield


def _wait_state(event_id: str, states: set, timeout: float = 20.0) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        r = client.get(f"/api/events/{event_id}")
        assert r.status_code == 200
        st = r.json()["state"]
        if st in states:
            return st
        time.sleep(0.05)
    raise AssertionError(f"timeout waiting {states}, last={st}")


def _create(**kw):
    body = {"venue_id": "venue_school", "type": "fire", "floor": 1,
            "x": 34, "y": 14, "severity": 0.35, "crowd_scale": 1.0,
            "development_speed": 0.2, **kw}
    r = client.post("/api/events", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def test_low_risk_auto_dispatch_full_result():
    ev = _create()
    eid = ev["event_id"]
    assert _wait_state(eid, {"dispatched"}) == "dispatched"
    j = client.get(f"/api/events/{eid}").json()
    assert j["threat"]["radius"] > 0
    assert j["threat"]["hazard_type"] == "fire"      # 回归：threat 必须透出灾种（曾为 null）
    assert j["threat"].get("profile")
    assert j["plans"]["main"]["max_utilization"] > 0
    assert j["risk"]["level"] in {"low", "medium", "high"}
    assert "【CASSIE 应急广播】" in j["broadcast"]["text"]
    assert "禁止乘坐电梯" in j["broadcast"]["text"]   # 广播须明确禁止乘梯（改为走安全楼梯）
    assert j["decision"]["explain"]
    steps = j["steps"]
    assert steps >= 8


def test_sse_follow_streams_until_done():
    eid = _create()["event_id"]
    r = client.get(f"/api/events/{eid}/stream")   # follow=1：一直推到终态
    assert r.status_code == 200
    payloads = [json.loads(ln[6:]) for ln in r.text.splitlines() if ln.startswith("data: ")]
    assert payloads[-1]["action"] == "done"
    assert payloads[-1]["state"] == "dispatched"
    assert {p.get("tool") for p in payloads} >= {"read_venue", "broadcast"}


def test_sse_stream_replays_trace():
    eid = _create()["event_id"]
    _wait_state(eid, {"dispatched"})
    r = client.get(f"/api/events/{eid}/stream?follow=0")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/event-stream")
    lines = [ln for ln in r.text.splitlines() if ln.startswith("data: ")]
    assert len(lines) >= 8
    payloads = [json.loads(ln[6:]) for ln in lines]
    tools = {p.get("tool") for p in payloads}
    assert {"read_venue", "assess_threat", "plan_routes", "optimize_flow",
            "grade_risk", "broadcast"} <= tools
    assert all(p.get("ts") for p in payloads)
    assert all(p.get("agent") for p in payloads)


def test_high_risk_waits_for_confirm_then_dispatch():
    eid = _create(floor=2, x=20, y=9, severity=0.85, crowd_scale=1.4,
                  development_speed=0.7)["event_id"]
    assert _wait_state(eid, {"awaiting_confirm"}) == "awaiting_confirm"
    pre = client.get(f"/api/events/{eid}").json()
    assert "broadcast" not in pre or not pre.get("broadcast")

    r = client.post(f"/api/events/{eid}/confirm",
                    json={"action": "approve", "operator": "值班员-测试", "reason": "演练"})
    assert r.status_code == 200
    assert _wait_state(eid, {"dispatched"}) == "dispatched"

    j = client.get(f"/api/events/{eid}").json()
    assert j["broadcast"]["text"]
    logs = client.get(f"/api/events/{eid}/logs").json()
    assert logs["audit"] and logs["audit"][0]["action"] == "approve"
    assert len(logs["steps"]) >= 8


def test_high_risk_reject_no_broadcast():
    eid = _create(floor=2, x=20, y=9, severity=0.9)["event_id"]
    _wait_state(eid, {"awaiting_confirm"})
    r = client.post(f"/api/events/{eid}/confirm",
                    json={"action": "reject", "operator": "值班员-测试", "reason": "误报"})
    assert r.status_code == 200
    assert _wait_state(eid, {"rejected"}) == "rejected"
    j = client.get(f"/api/events/{eid}").json()
    assert "broadcast" not in j or not j.get("broadcast")


def test_confirm_requires_awaiting_state():
    eid = _create()["event_id"]
    _wait_state(eid, {"dispatched"})
    r = client.post(f"/api/events/{eid}/confirm", json={"action": "approve"})
    assert r.status_code == 409


def test_history_returns_reference_card_and_second_decision_uses_it():
    e1 = _create()["event_id"]
    _wait_state(e1, {"dispatched"})
    e2 = _create(severity=0.6)["event_id"]
    _wait_state(e2, {"dispatched"})

    hist = client.get("/api/history").json()
    assert len(hist) >= 2
    assert hist[0]["reference"].startswith("历史参照：")
    assert hist[0]["profile"]["events"] >= 1

    j2 = client.get(f"/api/events/{e2}").json()
    assert "历史参照" in j2["decision"]["explain"]


def test_logs_and_status_endpoints():
    eid = _create()["event_id"]
    _wait_state(eid, {"dispatched"})
    logs = client.get(f"/api/events/{eid}/logs").json()
    assert logs["state"] == "dispatched"
    tools = [s["tool"] for s in logs["steps"]]
    assert "read_venue" in tools and "save_memory" in tools
    st = client.get("/api/status").json()
    assert st["state"] in {"standby", "awake", "emergency", "recovering"}
    assert "active_events" in st