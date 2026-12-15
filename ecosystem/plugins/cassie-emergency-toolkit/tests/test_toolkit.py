# -*- coding: utf-8 -*-
"""CASSIE 应急工具包自测：manifest 规范、工具可加载、invoke 可用、数值与 Skill 一致。"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
MANIFEST = json.loads((PKG / "manifest.json").read_text(encoding="utf-8"))


def _load(rel, cls):
    p = PKG / rel
    spec = importlib.util.spec_from_file_location(f"t_{p.stem}", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, cls)()


def test_manifest_fields():
    m = MANIFEST
    assert m["package_type"] == "plugin"
    assert m["id"] == PKG.name == "cassie-emergency-toolkit"
    assert m["version"] == "1.0.0"
    assert m["default_init_input"] == m["quick_inputs"][0]
    assert len(m["tags"]) == 3 and len(m["quick_inputs"]) == 3
    for t in m["tools"]:
        assert (PKG / t["file"]).is_file(), t["file"]
        assert t["class"] and t["display_name"]["zh"] and t["display_description"]["zh"]


def test_tools_load_and_cards():
    from openjiuwen.core.foundation.tool import Tool
    for t in MANIFEST["tools"]:
        tool = _load(t["file"], t["class"])
        assert isinstance(tool, Tool), t["class"]
        card = tool.card
        assert card.id and card.name, t["class"]
        ip = card.input_params
        assert isinstance(ip, dict) and ip.get("type") == "object" and "properties" in ip, t["class"]


def _run_json(cmd):
    """子进程 stdout 可能混入 openjiuwen 日志，取最后一行 JSON。"""
    out = subprocess.check_output(cmd, text=True, encoding="utf-8")
    lines = [ln for ln in out.strip().splitlines() if ln.strip()]
    return json.loads(lines[-1])


def test_example_run_all_tools():
    res = _run_json([sys.executable, str(PKG / "examples" / "run_toolkit.py")])
    assert len(res) == 7
    assert all(v["success"] for v in res.values()), res
    flow = res["optimize_flow"]["result"]
    assert 0 < flow["main_max_utilization"] <= 1.5


def test_consistency_with_skill():
    res = _run_json([sys.executable, str(PKG / "examples" / "run_toolkit.py")])["optimize_flow"]["result"]
    skill = PKG.parents[1] / "skills" / "cassie-evacuation-router" / "skill.py"
    s = _run_json([sys.executable, str(skill), "--floor", "1", "--x", "34", "--y", "14",
                   "--severity", "0.35", "--crowd", "1.0"])
    # 工具返回按 3 位小数舍入（step_flow 的 round），与 Skill 全精度值比较用 1e-3 容差
    assert abs(res["main_max_utilization"] - s["plans"]["main"]["max_utilization"]) < 1e-3
