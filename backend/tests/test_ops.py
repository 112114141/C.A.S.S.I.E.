# -*- coding: utf-8 -*-
"""企业运维能力测试：存活/就绪探针、Prometheus 指标、请求 ID、可选 Token、请求体上限。"""
from fastapi.testclient import TestClient

from app.main import app, settings

client = TestClient(app)


def test_healthz_liveness():
    r = client.get("/api/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "alive"
    assert "uptime_s" in body


def test_readyz_readiness():
    r = client.get("/api/readyz")
    body = r.json()
    assert r.status_code == 200, body
    assert body["venue"] is True
    assert body["db"] is True
    assert body["status"] == "ready"


def test_metrics_prometheus_text():
    client.get("/api/health")  # 产生一次请求计数
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "text/plain" in r.headers.get("content-type", "")
    text = r.text
    for needle in (
        "cassie_up 1",
        "cassie_uptime_seconds",
        "cassie_http_requests_total{",
        "cassie_engine_tool_calls_last",
        "cassie_llm_configured",
    ):
        assert needle in text, needle


def test_request_id_header():
    r = client.get("/api/healthz")
    assert r.headers.get("x-request-id")
    r2 = client.get("/api/healthz", headers={"X-Request-ID": "trace-abc"})
    assert r2.headers.get("x-request-id") == "trace-abc"


def test_body_too_large_rejected(monkeypatch):
    monkeypatch.setattr(settings, "max_body_bytes", 10)
    r = client.post("/api/events", content=b"x" * 200)
    assert r.status_code == 413


def test_optional_api_token(monkeypatch):
    monkeypatch.setattr(settings, "api_token", "secret-token")
    # 业务接口无 token -> 401；探针/指标免鉴权；带 token -> 通过
    assert client.get("/api/history").status_code == 401
    assert client.get("/api/healthz").status_code == 200
    assert client.get("/metrics").status_code == 200
    ok = client.get("/api/history", headers={"X-API-Token": "secret-token"})
    assert ok.status_code == 200
    ok2 = client.get("/api/history", headers={"Authorization": "Bearer secret-token"})
    assert ok2.status_code == 200