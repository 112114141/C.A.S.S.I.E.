# -*- coding: utf-8 -*-
"""生成 CASSIE「权威数值表」——用当前代码真实运行结果写死，避免文档口径漂移。

用法（在 backend 目录下）：
    PYTHONPATH=. .venv/Scripts/python.exe ../scripts/gen_reference_numbers.py
输出：docs/reference_numbers.md（并打印到终端）
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from app.core.pipeline import DecisionRun
from app.core.venue import load_venue
from app.core.threat_model import compute_threat

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "docs" / "reference_numbers.md"

# 与 backend/app/api/routes.py::examples 完全一致的 App 预设
CASES = {
    "A": {"desc": "场景A · 1F 合教二火灾（低风险·自动下发）",
          "payload": {"floor": 1, "type": "fire", "x": 8.75, "y": 9.5, "severity": 0.35,
                      "crowd_scale": 1.0, "development_speed": 0.2, "floors": [1, 2]}},
    "B": {"desc": "场景B · 2F 机房火灾（高风险·人工确认）",
          "payload": {"floor": 2, "type": "fire", "x": 23.7, "y": 19.0, "severity": 0.85,
                      "crowd_scale": 1.4, "development_speed": 0.7, "floors": [2, 3]}},
}

HAZARDS = [("fire", "火灾"), ("gas", "有毒气体泄漏"), ("explosion", "爆炸"),
           ("chemical", "化学品泄漏"), ("panic", "踩踏/人群恐慌")]


def git_hash() -> str:
    try:
        return subprocess.check_output(["git", "-C", str(REPO), "rev-parse", "--short", "HEAD"], text=True).strip()
    except Exception:  # noqa: BLE001
        return "unknown"


def venue_summary() -> dict:
    v = load_venue()
    nodes = sum(len(f["nodes"]) for f in v.floors)
    edges = sum(len(f["edges"]) for f in v.floors)
    areas = sum(len(f["areas"]) for f in v.floors)
    people = sum(a["people"] for f in v.floors for a in f["areas"])
    return {"floors": len(v.floors), "nodes": nodes, "edges": edges, "areas": areas, "people": people}


def main() -> None:
    vs = venue_summary()
    lines: list[str] = []
    lines.append("# CASSIE 权威数值表（自动生成，勿手改）\n")
    lines.append(f"> 生成脚本：`scripts/gen_reference_numbers.py`　｜　代码提交：`{git_hash()}`\n")
    lines.append("> 所有对外文档引用的演示数值以本表为准；数值由当前代码实跑得出，换算法后请重新生成。\n")

    lines.append("\n## 1. 场所规模（venue_school.json 实际汇总）\n")
    lines.append("| 楼层 | 节点 | 边 | 区域 | 在楼人数 |")
    lines.append("| --- | --- | --- | --- | --- |")
    lines.append(f"| {vs['floors']} 层 | {vs['nodes']} | {vs['edges']} | {vs['areas']} | **{vs['people']}** |")

    lines.append("\n## 2. 两个预设场景（App 按钮真实参数）\n")
    lines.append("| 场景 | 楼层窗口人数 | 初始最大出口利用率 | 主方案 | 备选1 | 备选2 | 预计总时长 | 风险等级 | 风险分 | 危险半径 | 暴露人数 |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    detail = {}
    for key, c in CASES.items():
        run = DecisionRun(c["payload"])
        per = run.step_perception()
        th = run.step_threat()
        fl = run.step_flow()
        rk = run.step_risk()
        detail[key] = {"desc": c["desc"], "payload": c["payload"], "people": per["people"],
                       "flow": fl, "risk": rk, "threat": th}
        lines.append(
            f"| {c['desc']} | {per['people']} | {fl['initial_max_utilization']:.3f} | "
            f"**{fl['main_max_utilization']:.3f}** | {fl['alt1']:.3f} | {fl['alt2']:.3f} | "
            f"{fl['est_total_time_min']:.2f} min | {rk.get('level')} | {rk.get('score')} | "
            f"{th['radius']:.2f} m | {th['exposed_people']:.1f} |")

    lines.append("\n## 3. 五类灾种危险半径（同一位置 1F(8.75,9.5)、severity=0.5、默认发展速度）\n")
    lines.append("| 灾种 | hazard_type | 危险半径 | 受影响节点 | 暴露人数 |")
    lines.append("| --- | --- | --- | --- | --- |")
    for t, cn in HAZARDS:
        hz = {"floor": 1, "x": 8.75, "y": 9.5, "type": t, "severity": 0.5, "development_speed": 0.2}
        th = compute_threat(hz, load_venue())
        lines.append(f"| {cn} | {th.get('hazard_type')} | {th['radius']:.2f} m | "
                     f"{len(th['affected_nodes'])} | {th['exposed_people']:.1f} |")

    lines.append("\n## 4. 机器可读快照（JSON）\n")
    lines.append("```json")
    lines.append(json.dumps({"venue": vs, "scenarios": detail}, ensure_ascii=False, indent=2))
    lines.append("```\n")

    text = "\n".join(lines) + "\n"
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
