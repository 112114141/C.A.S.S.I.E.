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
}


class GradeRiskTool(Tool):
    def __init__(self) -> None:
        super().__init__(
            ToolCard(
                id="grade_risk",
                name="grade_risk",
                description="风险分级：按 0.4严重度+0.3密度+0.2暴露比+0.1出口距离 计算 score，输出风险等级、置信度与触发规则。需要判断是否需人工确认时调用。",
                input_params={"type": "object", "properties": _EVENT_PROPS, "required": ["floor", "x", "y"]},
            )
        )

    async def invoke(self, inputs, **kwargs):
        try:
            p = dict(inputs or {})
            if any(k not in p for k in ("floor", "x", "y")):
                return {"success": False, "error": "缺少必填参数 floor/x/y"}
            out = _cassie_bridge.make_run(p).step_risk()
            return {"success": True, **out}
        except Exception as exc:  # noqa: BLE001
            return {"success": False, "error": f"{type(exc).__name__}: {exc}"}

    async def stream(self, inputs, **kwargs):
        yield await self.invoke(inputs, **kwargs)


__all__ = ["GradeRiskTool"]
