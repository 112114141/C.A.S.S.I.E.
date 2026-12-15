# -*- coding: utf-8 -*-
"""cassie-emergency-command-team 自测（不依赖 LLM / FastAPI）。"""
import json
import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
RUN = PKG / "run_team.py"
SKILL = PKG.parents[1] / "skills" / "cassie-evacuation-router" / "skill.py"   # PKG.parents[1] == ecosystem


def _run(script, args):
    out = subprocess.check_output([sys.executable, str(script), *args], text=True, encoding="utf-8")
    return json.loads(out)


def test_package_has_19_roles():
    m = json.loads((PKG / "manifest.json").read_text(encoding="utf-8"))
    assert m["package_type"] == "agent_group"
    assert m["name"] == "cassie-emergency-command-team"
    agents = m["agents"]
    assert len(agents) == 19 and len(set(agents)) == 19
    assert "leader" in agents
    for r in agents:
        d = PKG / "agents" / r
        assert (d / "manifest.json").is_file(), r
        rm = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
        assert rm["package_type"] == "agent_template", r
        assert (d / "persona").is_dir(), r
        assert list((d / "persona").glob("*.md")), r
    assert (PKG / "agents" / "leader" / "AGENT.md").is_file()


def test_high_risk_scenario_and_roles():
    out = _run(RUN, ["--floor", "2", "--x", "20", "--y", "9", "--severity", "0.85", "--crowd", "1.4"])
    assert out["result"]["risk"]["level"] == "high"
    assert out["result"]["plans"]["main"]["max_utilization"] <= 1.2
    assert len(out["roles"]) == 19
    assert any(r["role"] == "leader" and "await_confirm" in r["detail"] for r in out["roles"])


def test_consistent_with_skill():
    args = ["--floor", "1", "--x", "34", "--y", "14", "--severity", "0.35", "--crowd", "1.0"]
    a = _run(RUN, args)["result"]["plans"]["main"]["max_utilization"]
    b = _run(SKILL, args)["plans"]["main"]["max_utilization"]
    assert abs(a - b) < 1e-9, (a, b)
