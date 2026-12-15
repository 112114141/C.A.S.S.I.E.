# -*- coding: utf-8 -*-
"""CASSIE 工具桥：把主仓 backend 加入 sys.path，供插件内各工具复用同一套算法（避免算法复制漂移）。"""
from __future__ import annotations

import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
_BACKEND = _REPO / "backend"
if str(_BACKEND) not in sys.path:
    sys.path.insert(0, str(_BACKEND))


def make_run(payload: dict):
    """构造一次 DecisionRun（使用主仓 core 算法）。"""
    from app.core.pipeline import DecisionRun
    from app.core.venue import load_venue

    venue_path = (payload or {}).get("venue_path") or None
    return DecisionRun(payload or {}, load_venue(venue_path) if venue_path else load_venue())


def ensure_core() -> None:
    """确保 backend 在 sys.path（工具 import 侧调用）。"""
    if str(_BACKEND) not in sys.path:
        sys.path.insert(0, str(_BACKEND))
