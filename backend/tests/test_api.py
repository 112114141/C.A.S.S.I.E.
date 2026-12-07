"""API 冒烟测试（规格 6.6：≥4）。health / venues / venue 详情 / threat / risk / examples。"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_venues():
    r = client.get("/api/demo/venues")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list) and data[0]["floors"] >= 1


def test_venue_detail():
    r = client.get("/api/demo/venue/venue_school")
    assert r.status_code == 200
    j = r.json()
    assert "floors" in j and len(j["floors"]) >= 1
    assert "nodes" in j["floors"][0]


def test_algo_threat():
    r = client.post("/api/algo/threat", json={"floor": 1, "x": 30, "y": 20,
                                              "severity": 0.5, "development_speed": 0.2})
    assert r.status_code == 200
    assert r.json()["radius"] > 0


def test_algo_risk():
    r = client.post("/api/algo/risk", json={"severity": 0.8, "crowd_density_norm": 0.5,
                                            "exposed_ratio": 0.5, "nearest_exit_dist_norm": 0.5})
    assert r.status_code == 200
    assert r.json()["level"] in {"low", "medium", "high"}


def test_examples():
    r = client.get("/api/demo/examples")
    assert r.status_code == 200
    j = r.json()
    assert "low_risk" in j and "high_risk" in j
