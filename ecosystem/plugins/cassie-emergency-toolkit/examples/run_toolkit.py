#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CASSIE 应急工具包 · 无 LLM 串联示例：按顺序调用 7 个 Tool 并打印结果摘要。

用法：python examples/run_toolkit.py [--pretty]
"""
from __future__ import annotations

import argparse
import asyncio
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TOOLS = [
    ("tools/read_venue_tool.py", "ReadVenueTool"),
    ("tools/assess_threat_tool.py", "AssessThreatTool"),
    ("tools/plan_routes_tool.py", "PlanRoutesTool"),
    ("tools/optimize_flow_tool.py", "OptimizeFlowTool"),
    ("tools/grade_risk_tool.py", "GradeRiskTool"),
    ("tools/draft_broadcast_tool.py", "DraftBroadcastTool"),
    ("tools/venue_connector_tool.py", "VenueConnectorTool"),
]

EVENT = {"floor": 1, "x": 34, "y": 14, "type": "fire", "severity": 0.35, "crowd_scale": 1.0}
SAMPLE_VENUE = {"name": "demo", "floors": [{"level": 1, "nodes": [{"id": "n1"}], "edges": [], "areas": []}]}


def load_tool(rel: str, cls: str):
    p = ROOT / rel
    spec = importlib.util.spec_from_file_location(f"cassie_tool_{p.stem}", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, cls)()


async def run_all() -> dict:
    out: dict = {}
    for rel, cls in TOOLS:
        tool = load_tool(rel, cls)
        card = tool.card
        if rel.endswith("venue_connector_tool.py"):
            inputs = {"venue": SAMPLE_VENUE}
        elif rel.endswith("read_venue_tool.py"):
            inputs = {"floors": [1, 2]}
        else:
            inputs = dict(EVENT)
        res = await tool.invoke(inputs)
        out[card.name] = {"success": bool(res.get("success")), "keys": sorted(res.keys()), "result": res}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pretty", action="store_true")
    a = ap.parse_args(argv)
    res = asyncio.run(run_all())
    json.dump(res, sys.stdout, ensure_ascii=False, indent=2 if a.pretty else None)
    sys.stdout.write("\n")
    return 0 if all(v["success"] for v in res.values()) else 1


if __name__ == "__main__":
    import sys
    raise SystemExit(main())
