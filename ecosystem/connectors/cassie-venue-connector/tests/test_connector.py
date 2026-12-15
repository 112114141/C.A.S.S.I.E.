# -*- coding: utf-8 -*-
"""cassie-venue-connector 自测：转换成功 + 产出可被 backend.load_venue 加载 + 错误检测。"""
import json
import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[4]
CONVERT = PKG / "convert.py"
SAMPLE = PKG / "examples" / "sample_draft.json"


def _run(args):
    p = subprocess.run([sys.executable, str(CONVERT), *args], capture_output=True, text=True, encoding="utf-8")
    out = [ln for ln in p.stdout.splitlines() if ln.strip()][-1]
    return p.returncode, json.loads(out)


def test_convert_sample_ok(tmp_path):
    out_file = tmp_path / "venue_out.json"
    rc, res = _run(["--in", str(SAMPLE), "--out", str(out_file)])
    assert rc == 0 and res["ok"], res
    assert res["summary"]["floors"] == 2 and res["summary"]["nodes"] == 6 and res["summary"]["areas"] == 3
    # 产出可被主仓 load_venue 加载
    sys.path.insert(0, str(REPO / "backend"))
    from app.core.venue import load_venue, summary
    v = load_venue(str(out_file))
    s = summary(v)
    assert s["floors"] == 2 and s["areas"] == 3
    assert any(e["capacity_per_min"] == 240 for e in s["exits"])


def test_invalid_edge_endpoint_detected(tmp_path):
    doc = json.loads(SAMPLE.read_text(encoding="utf-8"))
    doc["floors"][0]["edges"].append({"from": "f1_n1", "to": "not_exist", "length_m": 3})
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    rc, res = _run(["--in", str(bad)])
    assert rc == 1 and not res["ok"]
    assert any("边端点不存在" in e for e in res["errors"])
