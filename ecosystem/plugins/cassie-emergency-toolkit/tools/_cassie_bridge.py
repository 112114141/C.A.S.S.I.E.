# -*- coding: utf-8 -*-
"""CASSIE 工具桥：把算法内核接到插件工具上（支持两种模式）。

- **自包含（分发给别人）**：`<tools>/_core/` + `<tools>/data/venue_school.json`
- **仓库模式**：回退到 `<repo>/backend/app/core`
"""
from __future__ import annotations

import sys
from pathlib import Path

_TOOLS = Path(__file__).resolve().parent
_CORE = _TOOLS / "_core"
_VENUE = _TOOLS / "data" / "venue_school.json"
SELF_CONTAINED = (_CORE / "pipeline.py").is_file()

if SELF_CONTAINED:
    if str(_TOOLS) not in sys.path:
        sys.path.insert(0, str(_TOOLS))
else:
    _BACKEND = _TOOLS.parents[4] / "backend"
    if str(_BACKEND) not in sys.path:
        sys.path.insert(0, str(_BACKEND))


def default_venue() -> str | None:
    """自包含模式返回包内 venue 数据路径；仓库模式返回 None（由 core 自带默认）。"""
    return str(_VENUE) if SELF_CONTAINED and _VENUE.is_file() else None


def venue_api():
    """返回 (load_venue, summary)。"""
    if SELF_CONTAINED:
        from _core.venue import load_venue, summary  # noqa: PLC0415
    else:
        from app.core.venue import load_venue, summary  # noqa: PLC0415
    return load_venue, summary


def make_run(payload: dict):
    """构造一次 DecisionRun（自包含或仓库模式，算法同源）。"""
    if SELF_CONTAINED:
        from _core.pipeline import DecisionRun  # noqa: PLC0415
        from _core.venue import load_venue  # noqa: PLC0415
    else:
        from app.core.pipeline import DecisionRun  # noqa: PLC0415
        from app.core.venue import load_venue  # noqa: PLC0415

    venue_path = (payload or {}).get("venue_path") or default_venue()
    return DecisionRun(payload or {}, load_venue(venue_path) if venue_path else load_venue())


def ensure_core() -> None:
    """兼容旧调用：路径已在模块导入时挂好。"""
    return None