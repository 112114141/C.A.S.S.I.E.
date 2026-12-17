# -*- coding: utf-8 -*-
"""非法输入容错测试（规格 §13：空事件/负数人流/超大严重度 -> 400 + 不崩溃）。"""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

BASE = {"venue_id": "venue_school", "type": "fire", "floor": 1, "x": 8.75, "y": 9.5}


def post(**over):
    body = dict(BASE)
    body.update(over)
    return client.post("/api/events", json=body)


def test_unknown_venue_404():
    r = post(venue_id="no_such_venue")
    assert r.status_code == 404


def test_unknown_type_400():
    r = post(type="nuke")
    assert r.status_code == 400
    assert "unsupported type" in r.json()["detail"]


def test_floor_out_of_range_400():
    assert post(floor=0).status_code == 400
    assert post(floor=13).status_code == 400


def test_coords_out_of_bounds_400():
    assert post(x=-5).status_code == 400
    assert post(x=999).status_code == 400
    assert post(y=999).status_code == 400


def test_severity_out_of_range_400():
    assert post(severity=-0.1).status_code == 400
    assert post(severity=1.5).status_code == 400


def test_negative_crowd_400():
    assert post(crowd_scale=-1).status_code == 400


def test_development_speed_out_of_range_400():
    assert post(development_speed=3).status_code == 400


def test_missing_required_fields_422():
    r = client.post("/api/events", json={"venue_id": "venue_school", "type": "fire", "floor": 1})
    assert r.status_code == 422


def test_empty_body_422():
    r = client.post("/api/events", json={})
    assert r.status_code == 422