# -*- coding: utf-8 -*-
from __future__ import annotations

import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))
import _cassie_bridge  # noqa: F401,E402

from openjiuwen.core.foundation.tool import Tool, ToolCard  # noqa: E402

_EVENT_PROPS = {
    "floor": {"type": "integer", "description": "事发楼层，如 1"},
    "x": {"type": "number", "description": "事发点 x 坐标（米）"},
    "y": {"type": "number", "description": "事发点 y 坐标（米）"},
    "type": {"type": "string", "description": "灾种：fire/panic/gas/explosion/chemical"},
    "severity": {"type": "number", "description": "严重度 0–1"},
    "crowd_scale": {"type": "number", "description": "人流倍率，默认 1.0"},
    "development_speed": {"type": "number", "description": "发展速度 0–1，默认 0.2"},
    "floors": {"type": "array", "items": {"type": "integer"}, "description": "受影响楼层（可选）"},
    "plan_id": {"type": "string", "description": "采用方案：main/alt1/alt2，默认 main"},
}


class DraftBroadcastTool(Tool):
    def __init__(self) -> None:
        super().__init__(
            ToolCard(
                id="draft_broadcast",
                name="draft_broadcast",
                description="广播文案：按选定方案生成中文应急广播文本（位置/半径/楼层/出口顺序/行动要点/等级与时长）。需要下发通知文案时调用。",
                input_params={"type": "object", "properties": _EVENT_PROPS, "required": ["floor", "x", "y"]},
            )
        )

    async def invoke(self, inputs, **kwargs):
        try:
            p = dict(inputs or {})
            if any(k not in p for k in ("floor", "x", "y")):
                return {"success": False, "error": "缺少必填参数 floor/x/y"}
            pid = str(p.get("plan_id") or "main")
            if pid not in ("main", "alt1", "alt2"):
                return {"success": False, "error": "plan_id 只能是 main/alt1/alt2"}
            run = _cassie_bridge.make_run(p)
            run.ensure_all()
            text = run.broadcast_text(pid)
            plan = run.plans.get(pid) or run.plans["main"]
            return {
                "success": True, "plan_id": pid, "text": text,
                "risk_level": run.risk_info["level"],
                "max_utilization": round(plan["max_utilization"], 3),
                "est_total_time_min": round(plan["est_total_time_min"], 2),
            }
        except Exception as exc:  # noqa: BLE001
            return {"success": False, "error": f"{type(exc).__name__}: {exc}"}

    async def stream(self, inputs, **kwargs):
        yield await self.invoke(inputs, **kwargs)


__all__ = ["DraftBroadcastTool"]
