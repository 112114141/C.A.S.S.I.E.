"""Day1 冒烟测试：健康检查 + 场景列表（不需要 openjiuwen/LLM）。"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_ok():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert "openjiuwen" in body


def test_venues_list():
    r = client.get("/api/demo/venues")
    assert r.status_code == 200
    data = r.json()
    assert isinstance(data, list)
    if data:
        assert data[0]["floors"] >= 1
