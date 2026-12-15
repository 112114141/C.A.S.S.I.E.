# -*- coding: utf-8 -*-
from __future__ import annotations

from openjiuwen.core.foundation.tool import Tool, ToolCard


class VenueConnectorTool(Tool):
    def __init__(self) -> None:
        super().__init__(
            ToolCard(
                id="venue_connector",
                name="venue_connector",
                description="建筑图连接器：校验一份建筑 JSON（floors[].nodes/edges/areas）是否符合 CASSIE venue 标准结构，返回楼层/节点/边/区域计数或错误清单。接入新建筑时调用。",
                input_params={
                    "type": "object",
                    "properties": {
                        "venue": {"type": "object",
                                  "description": "建筑图对象：{name?, size_m?, floors:[{level, nodes[], edges[], areas[]}]}"},
                    },
                    "required": ["venue"],
                },
            )
        )

    async def invoke(self, inputs, **kwargs):
        try:
            data = (inputs or {}).get("venue")
            if not isinstance(data, dict):
                return {"success": False, "error": "venue 必须是对象"}
            floors = data.get("floors")
            if not isinstance(floors, list) or not floors:
                return {"success": False, "error": "venue.floors 必须是非空数组"}

            errors: list[str] = []
            n_nodes = n_edges = n_areas = 0
            levels: list[int] = []
            for i, fl in enumerate(floors):
                if not isinstance(fl, dict) or "level" not in fl:
                    errors.append(f"floors[{i}] 缺少 level")
                    continue
                try:
                    levels.append(int(fl["level"]))
                except (TypeError, ValueError):
                    errors.append(f"floors[{i}].level 必须是整数")
                for key in ("nodes", "edges", "areas"):
                    val = fl.get(key, [])
                    if not isinstance(val, list):
                        errors.append(f"floors[{i}].{key} 必须是数组")
                n_nodes += len(fl.get("nodes", []) if isinstance(fl.get("nodes"), list) else [])
                n_edges += len(fl.get("edges", []) if isinstance(fl.get("edges"), list) else [])
                n_areas += len(fl.get("areas", []) if isinstance(fl.get("areas"), list) else [])

            if errors:
                return {"success": False, "error": "; ".join(errors[:6]), "errors": errors}
            return {
                "success": True, "connector": "cassie-venue-connector",
                "standard": "CASSIE venue schema v1",
                "name": data.get("name", ""),
                "floors": len(floors), "levels": sorted(levels),
                "nodes": n_nodes, "edges": n_edges, "areas": n_areas,
            }
        except Exception as exc:  # noqa: BLE001
            return {"success": False, "error": f"{type(exc).__name__}: {exc}"}

    async def stream(self, inputs, **kwargs):
        yield await self.invoke(inputs, **kwargs)


__all__ = ["VenueConnectorTool"]
