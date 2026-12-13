# -*- coding: utf-8 -*-
"""cassie-evacuation-router 技能的独立单测（不依赖 FastAPI / LLM）。

运行：python -m pytest tests/test_skill.py -q  （在技能目录下）
"""
import json
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skill.py"


def _run(args):
    out = subprocess.check_output(
        [sys.executable, str(SKILL), *args], text=True, encoding="utf-8")
    return json.loads(out)


def test_low_risk_scenario_fields():
    r = _run(["--floor", "1", "--x", "34", "--y", "14",
              "--severity", "0.35", "--crowd", "1.0"])
    assert r["input"]["floor"] == 1
    assert "threat" in r and "radius" in r["threat"]
    assert "plans" in r and "main" in r["plans"] and "alt1" in r["plans"] and "alt2" in r["plans"]
    main = r["plans"]["main"]["max_utilization"]
    assert 0.0 < main <= 1.5, main
    assert r["risk"]["level"] in ("low", "medium", "high")


def test_high_risk_scenario_is_high():
    r = _run(["--floor", "2", "--x", "20", "--y", "9",
              "--severity", "0.85", "--crowd", "1.4"])
    assert r["risk"]["level"] == "high"
    assert r["plans"]["main"]["max_utilization"] <= 1.2


def test_event_file_input(tmp_path):
    ev = {"floor": 1, "x": 34, "y": 14, "type": "fire",
          "severity": 0.35, "crowd_scale": 1.0, "floors": [1, 2]}
    p = tmp_path / "event.json"
    p.write_text(json.dumps(ev), encoding="utf-8")
    r = _run(["--event", str(p)])
    assert r["input"]["floor"] == 1
    assert len(r["plans"]["main"]["routes"]) > 0
