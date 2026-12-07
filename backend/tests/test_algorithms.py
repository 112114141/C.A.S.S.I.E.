"""算法层单元测试（规格 6.6：威胁 4 / Dijkstra 4 / 分流 4 / 分级 4，另加置信度）。

使用直接构造的 Venue 数据类，保证数值可确定、可复现。
"""
import math

from app.core.graph import compute_routes, edge_cost
from app.core.risk_rules import (compute_confidence, data_completeness, evaluate_risk,
                                  grade_risk, risk_score)
from app.core.split_flow import build_plans
from app.core.threat_model import compute_threat
from app.core.venue import Area, Edge, Node, Venue

# ---------- 测试夹具 ----------


def simple_venue() -> Venue:
    nodes = {
        "c": Node("c", 0, 0, "corridor", 1),
        "s": Node("s", 10, 0, "corridor", 1),
        "e1": Node("e1", 20, 0, "exit", 1, capacity_per_min=60),
        "e2": Node("e2", -10, 0, "exit", 1, capacity_per_min=60),
    }
    edges = [
        Edge("c", "s", 10, 2.4, 150),
        Edge("s", "e1", 10, 2.4, 150),
        Edge("c", "e2", 10, 2.4, 150),
    ]
    areas = [Area("a1", "room", "classroom", 50, (0.0, 0.0), 1)]
    return Venue("v", "test", nodes, edges, areas, [{"level": 1}], {"w": 20, "h": 20})


def diamond_venue() -> Venue:
    """c 到出口 e 有两条路：c-A-e（主）/ c-B-e（次）。"""
    nodes = {
        "c": Node("c", 0, 0, "corridor", 1),
        "A": Node("A", 10, 0, "corridor", 1),
        "B": Node("B", 0, 10, "corridor", 1),
        "e": Node("e", 20, 10, "exit", 1, capacity_per_min=120),
    }
    edges = [
        Edge("c", "A", 10, 2.4, 150),
        Edge("A", "e", math.hypot(10, 10), 2.4, 150),
        Edge("c", "B", 10, 2.4, 150),
        Edge("B", "e", 20, 2.4, 150),
    ]
    areas = [Area("a1", "room", "classroom", 50, (0.0, 0.0), 1)]
    return Venue("v", "test", nodes, edges, areas, [{"level": 1}], {"w": 20, "h": 20})


def split_venue() -> Venue:
    """中心枢纽 + 4 个远出口（各 60/min），4 个区域各 105 人，共 420 人。"""
    nodes = {"hub": Node("hub", 0, 0, "corridor", 1)}
    edges = []
    dirs = {"e1": (80, 0), "e2": (-80, 0), "e3": (0, 80), "e4": (0, -80)}
    for eid, (x, y) in dirs.items():
        nodes[eid] = Node(eid, x, y, "exit", 1, capacity_per_min=60)
        edges.append(Edge("hub", eid, 80, 2.4, 150))
    areas = [Area(f"a{i}", "room", "classroom", 105, (0.0, 0.0), 1) for i in range(1, 5)]
    return Venue("v", "split", nodes, edges, areas, [{"level": 1}], {"w": 200, "h": 200})


# ---------- 6.1 威胁评估（4） ----------

def test_threat_radius_formula():
    v = simple_venue()
    res = compute_threat({"floor": 1, "x": 0, "y": 0, "severity": 0.5,
                          "development_speed": 0.2}, v)
    # R = 8 * (0.5+0.5) * (1 + 0.3*0.2*5) = 8*1.0*1.3 = 10.4
    assert abs(res["radius"] - 10.4) < 1e-9


def test_threat_affected_nodes():
    v = simple_venue()
    res = compute_threat({"floor": 1, "x": 0, "y": 0, "severity": 0.5,
                          "development_speed": 0.2}, v)
    # 半径 10.4：c(0)、s(10)、e2(-10) 在内；e1(20) 在外
    assert set(res["affected_nodes"]) == {"c", "s", "e2"}


def test_threat_exposed_people_partial():
    v = simple_venue()
    v.areas = [Area("a1", "room", "classroom", 50, (5.0, 0.0), 1)]
    res = compute_threat({"floor": 1, "x": 0, "y": 0, "severity": 0.5,
                          "development_speed": 0.2}, v)
    # ratio = 1 - 5/10.4 = 0.51923...  exposed = 50 * 0.51923
    expected = 50 * (1 - 5.0 / 10.4)
    assert abs(res["exposed_people"] - expected) < 1e-6


def test_threat_deterministic():
    v = simple_venue()
    h = {"floor": 1, "x": 3, "y": 2, "severity": 0.6, "development_speed": 0.4}
    a = compute_threat(h, v)
    b = compute_threat(h, v)
    assert a == b


# ---------- 6.2 Dijkstra（4） ----------

def test_routes_no_hazard_shortest():
    v = simple_venue()
    res = compute_routes(v, None)
    routes = res["a1"]["routes"]
    # 无危险源：最近出口应为 e2（路径 c-e2 长度 10 < c-s-e1 20）
    assert routes[0]["exit_id"] == "e2"
    assert routes[0]["path"] == ["c", "e2"]


def test_routes_hazard_reroute_around_danger():
    v = diamond_venue()
    # 危险源放在 c-A 边中点(5,0)：阻断 c-A，迫使走 c-B-e
    hazard = {"floor": 1, "x": 5.0, "y": 0.0, "severity": 0.5, "development_speed": 0.2}
    res = compute_routes(v, hazard)
    paths = [r["path"] for r in res["a1"]["routes"]]
    assert ["c", "B", "e"] in paths
    assert all("A" not in p for p in paths)  # 不穿越危险区


def test_edge_cost_danger_penalty_ten_times():
    # 端点 c 在危险区(d<R)、中点(10,0)距 hazard=10 > R/2=5.2（可通行）→ 代价 ×10
    nodes = {"c": Node("c", 0, 0, "corridor", 1), "p": Node("p", 20, 0, "corridor", 1)}
    e = Edge("c", "p", 20, 2.4, 150)
    v = Venue("v", "t", nodes, [e], [], [{"level": 1}], {})
    hazard = {"floor": 1, "x": 0.0, "y": 0.0, "severity": 0.5, "development_speed": 0.2}
    radius = compute_threat(hazard, v)["radius"]  # 10.4
    base = edge_cost(e, v, None, None, 1.0)
    pen = edge_cost(e, v, hazard, radius, 1.0)
    assert math.isfinite(pen)
    assert abs(pen / base - 10.0) < 1e-9


def test_routes_multi_area_entries():
    v = simple_venue()
    v.areas = [
        Area("a1", "r1", "classroom", 30, (0.0, 0.0), 1),
        Area("a2", "r2", "classroom", 40, (10.0, 0.0), 1),
    ]
    res = compute_routes(v, None)
    assert set(res.keys()) == {"a1", "a2"}
    for aid in ("a1", "a2"):
        assert len(res[aid]["routes"]) >= 1


# ---------- 6.3 防踩踏分流（4） ----------

def test_split_420_people_4_exits_under_09():
    v = split_venue()
    plans = build_plans(v, None, crowd_scale=1.0)
    assert plans["main"]["max_utilization"] < 0.9


def test_split_overload_reduces_max_util():
    v = split_venue()
    plans = build_plans(v, None, crowd_scale=1.0)
    assert plans["initial_max_utilization"] > 0.9  # 初始全挤一个出口
    assert plans["main"]["max_utilization"] < plans["initial_max_utilization"]


def test_split_plans_have_required_keys():
    v = split_venue()
    plans = build_plans(v, None, crowd_scale=1.0)
    for key in ("main", "alt1", "alt2"):
        p = plans[key]
        for f in ("routes", "exit_utilization", "est_total_time_min",
                  "max_utilization", "assigned_people"):
            assert f in p


def test_split_preserves_total_people():
    v = split_venue()
    plans = build_plans(v, None, crowd_scale=1.0)
    total = sum(plans["main"]["assigned_people"].values())
    assert abs(total - 420.0) < 1e-6


# ---------- 6.4 风险分级（4） ----------

def test_risk_score_formula():
    s = risk_score(0.5, 0.5, 0.5, 0.5)
    assert abs(s - 0.5) < 1e-9


def test_risk_high_by_score():
    g = grade_risk(1.0, 1.0, 1.0, 0.0)
    assert g["level"] == "high"
    assert g["score"] >= 0.75


def test_risk_low_by_score():
    g = grade_risk(0.0, 0.0, 0.0, 1.0)
    assert g["level"] == "low"
    assert g["score"] < 0.45


def test_risk_high_when_severity_and_density_high():
    # score 中等，但 severity 高且人员密度>阈值 → 触发高风险规则
    g = grade_risk(0.8, 0.2, 0.2, 0.5, crowd_density=5.0, crowd_threshold=4.0)
    assert g["level"] == "high"
    assert "severity=high & crowd_density>threshold" in g["triggered_rules"]


# ---------- 6.5 置信度（加测） ----------

def test_confidence_full_and_reduced():
    full = compute_confidence(data_completeness(True, True, True), 1.0)  # 0.5+0.3+0.2=1.0
    assert abs(full - 1.0) < 1e-9
    missing_one = compute_confidence(data_completeness(True, True, False), 1.0)
    assert missing_one < full


def test_evaluate_risk_returns_confidence_pct():
    out = evaluate_risk(0.5, 0.4, 0.3, 0.5)
    assert 0 <= out["confidence"] <= 1
    assert 0 <= out["confidence_pct"] <= 100
    assert out["level"] in {"low", "medium", "high"}
