# -*- coding: utf-8 -*-
"""再分配有效性：关闭再分配时峰值应不低于开启时；每个出口都必须有人走。"""
from app.core.realtime import simulate
from app.core.split_flow import build_plans
from app.core.venue import load_venue

LOW = {"floor": 1, "x": 8.75, "y": 9.5, "type": "fire", "severity": 0.35, "development_speed": 0.2}


def test_reassign_lowers_or_keeps_peak():
    v = load_venue()
    with_r = simulate(v, LOW, 1.0, [1, 2], step_s=30, reassign=True)
    without = simulate(v, LOW, 1.0, [1, 2], step_s=30, reassign=False)
    assert with_r["summary"]["reassign_count"] > 0, "低人流也应触发拥堵再分配"
    assert with_r["summary"]["peak_utilization"] <= without["summary"]["peak_utilization"] + 1e-6, \
        f"再分配后峰值应不高于关闭时：{with_r['summary']['peak_utilization']} vs {without['summary']['peak_utilization']}"


def test_every_capacity_exit_gets_people():
    v = load_venue()
    for floors, crowd in (([1, 2], 1.0), ([2, 3], 1.4)):
        plans = build_plans(v, LOW, crowd, floors)
        assigned = plans["main"]["assigned_people"]
        zero = [eid for eid, n in assigned.items() if n <= 0]
        assert not zero, f"这些出口没人走：{zero}（floors={floors}）"
