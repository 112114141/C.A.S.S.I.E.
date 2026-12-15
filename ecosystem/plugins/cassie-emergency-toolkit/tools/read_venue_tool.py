# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
import _cassie_bridge  # noqa: F401,E402

from openjiuwen.core.foundation.tool import Tool, ToolCard  # noqa: E402


class ReadVenueTool(Tool):
    def __init__(self) -> None:
        super().__init__(
            ToolCard(
                id="read_venue",
                name="read_venue",
                description="读取建筑场所信息（楼层、区域数、在楼人数、出口容量）。需要了解建筑或人群规模时调用。",
                input_params={
                    "type": "object",
                    "properties": {
                        "floors": {"type": "array", "items": {"type": "integer"},
                                   "description": "可选：只统计这些楼层，如 [1,2]"},
                        "venue_path": {"type": "string", "description": "可选：venue JSON 文件路径；缺省用内置 venue_school.json"},
                    },
                },
            )
        )

    async def invoke(self, inputs, **kwargs):
        try:
            p = inputs or {}
            _cassie_bridge.ensure_core()
            from app.core.venue import load_venue, summary

            v = load_venue(p.get("venue_path") or None)
            out = summary(v)
            fl = p.get("floors")
            if fl:
                sel = {int(x) for x in fl}
                out["people"] = sum(a.people for a in v.areas if a.floor in sel)
                out["areas"] = sum(1 for a in v.areas if a.floor in sel)
            else:
                out["people"] = sum(a.people for a in v.areas)
            return {"success": True, **out}
        except Exception as exc:  # noqa: BLE001
            return {"success": False, "error": f"{type(exc).__name__}: {exc}"}

    async def stream(self, inputs, **kwargs):
        yield await self.invoke(inputs, **kwargs)


__all__ = ["ReadVenueTool"]
