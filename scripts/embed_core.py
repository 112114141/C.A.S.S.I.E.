# -*- coding: utf-8 -*-
"""把 backend/app/core 与 venue 数据内嵌到可分发的生态资产（自包含化）。

每个目标获得：
  <target>/_core/{__init__,venue,graph,threat_model,split_flow,risk_rules,pipeline}.py
  <target>/data/venue_school.json

运行：python scripts/embed_core.py（在仓库根）
"""
from __future__ import annotations

import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
CORE = REPO / "backend" / "app" / "core"
VENUE = REPO / "backend" / "app" / "data" / "venue_school.json"

MODULES = ["venue.py", "graph.py", "threat_model.py", "split_flow.py", "risk_rules.py", "pipeline.py"]

# 目标目录（相对于仓库根）
TARGETS = [
    "ecosystem/skills/cassie-evacuation-router",
    "ecosystem/plugins/cassie-emergency-toolkit/tools",
    "ecosystem/agent-groups/cassie-emergency-command-team",
]


def embed(target: Path) -> None:
    core_dir = target / "_core"
    data_dir = target / "data"
    core_dir.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)
    init = core_dir / "__init__.py"
    if not init.exists():
        init.write_text(
            '"""CASSIE 算法内核（从 backend/app/core 内嵌，保证与 DEMO 数值同源）。"""\n',
            encoding="utf-8",
        )
    for name in MODULES:
        shutil.copy2(CORE / name, core_dir / name)
    shutil.copy2(VENUE, data_dir / "venue_school.json")
    print(f"[embed] {target.relative_to(REPO)}  -> _core({len(MODULES)}) + data/venue_school.json")


def main() -> None:
    assert CORE.is_dir(), CORE
    assert VENUE.is_file(), VENUE
    for rel in TARGETS:
        embed(REPO / rel)


if __name__ == "__main__":
    main()