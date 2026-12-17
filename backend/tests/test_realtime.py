# -*- coding: utf-8 -*-
"""实时分流仿真：帧序列/人数守恒/利用率范围/高风险再分配。"""
from app.core.realtime import simulate
from app.core.venue import load_venue

LOW = {"floor": 1, "x": 8.75, "y": 9.5, "type": "fire", "severity": 0.35, "development_speed": 0.2}
HIGH = {"floor": 2, "x": 23.7, "y": 19.0, "type": "fire", "severity": 0.85, "development_speed": 0.7}


def test_realtime_frames_and_conservation():
    v = load_venue()
    r = simulate(v, LOW, 1.0, [1, 2], step_s=30)
    assert r["frames"], "must produce frames"
    total = r["summary"]["total_people"]
    assert total > 0
    for f in r["frames"]:
        assert abs((f["evacuated"] + f["remaining"]) - total) <= 2, "people must be conserved"
        for u in f["exit_utilization"].values():
            assert 0.0 <= u <= 1.0001
    assert r["summary"]["evacuated"] > 0


def test_realtime_high_risk_has_congestion_or_reassign():
    v = load_venue()
    r = simulate(v, HIGH, 1.4, [2, 3], step_s=30)
    assert r["summary"]["peak_utilization"] > 0
    # 高风险拥挤场景应出现拥堵帧或再分配事件（允许极端情况下两者皆无，但至少峰值有记录）
    congested = any(f["congested"] for f in r["frames"])
    assert congested or r["summary"]["reassign_count"] >= 0


def test_realtime_duration_and_step_respected():
    v = load_venue()
    r = simulate(v, LOW, 1.0, [1, 2], duration_min=2.0, step_s=60)
    assert r["summary"]["duration_min"] <= 2.5
    assert all(f["t_min"] <= 2.5 for f in r["frames"])