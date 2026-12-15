#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cassie-venue-connector —— 把建筑草稿 JSON 规范化为 CASSIE venue 标准结构。

用途：接入新建筑时，把「楼层/节点/边/区域」草稿校验并补默认值，产出可被
`backend/app/core/venue.py::load_venue` 直接加载的 venue.json（再喂给
cassie-evacuation-router Skill / cassie-emergency-toolkit 插件）。

用法：
  python convert.py --in draft.json --out venue_out.json
  python convert.py --in draft.json            # 只校验并打印摘要

退出码：0 成功；1 校验失败（列出 errors）。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _num(v, default=0.0):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def convert(doc: dict) -> dict:
    errors: list[str] = []
    if not isinstance(doc, dict):
        return {"ok": False, "errors": ["输入必须是 JSON 对象"], "venue": None, "summary": {}}

    out = {
        "id": str(doc.get("id") or "venue_custom"),
        "name": str(doc.get("name") or ""),
        "size_m": doc.get("size_m") if isinstance(doc.get("size_m"), dict) else {"w": 62.5, "h": 34.0},
        "floors": [],
    }
    floors = doc.get("floors")
    if not isinstance(floors, list) or not floors:
        errors.append("floors 必须是非空数组")
        return {"ok": False, "errors": errors, "venue": out, "summary": {}}

    node_ids: set[str] = set()
    n_nodes = n_edges = n_areas = 0
    for i, fl in enumerate(floors):
        if not isinstance(fl, dict) or "level" not in fl:
            errors.append(f"floors[{i}] 缺少 level")
            continue
        level = int(_num(fl.get("level"), 0))
        nodes = fl.get("nodes") if isinstance(fl.get("nodes"), list) else []
        edges = fl.get("edges") if isinstance(fl.get("edges"), list) else []
        areas = fl.get("areas") if isinstance(fl.get("areas"), list) else []

        out_nodes = []
        for j, n in enumerate(nodes):
            if not isinstance(n, dict) or not n.get("id"):
                errors.append(f"floors[{i}].nodes[{j}] 缺少 id")
                continue
            nid = str(n["id"])
            if nid in node_ids:
                errors.append(f"节点 id 重复: {nid}")
                continue
            node_ids.add(nid)
            item = {
                "id": nid, "x": _num(n.get("x")), "y": _num(n.get("y")),
                "type": str(n.get("type") or "corridor"),
            }
            if "capacity_per_min" in n:
                item["capacity_per_min"] = _num(n.get("capacity_per_min"))
            if "to_level" in n and n.get("to_level") is not None:
                item["to_level"] = int(_num(n.get("to_level")))
            out_nodes.append(item)

        out_edges = []
        for j, e in enumerate(edges):
            if not isinstance(e, dict) or not e.get("from") or not e.get("to"):
                errors.append(f"floors[{i}].edges[{j}] 缺少 from/to")
                continue
            out_edges.append({
                "from": str(e["from"]), "to": str(e["to"]),
                "length_m": _num(e.get("length_m")),
                "width_m": _num(e.get("width_m"), 2.0),
                "capacity": _num(e.get("capacity"), 150.0),
                "cross_floor": bool(e.get("cross_floor", False)),
            })

        out_areas = []
        for j, a in enumerate(areas):
            if not isinstance(a, dict) or not a.get("id"):
                errors.append(f"floors[{i}].areas[{j}] 缺少 id")
                continue
            anchor = a.get("anchor") if isinstance(a.get("anchor"), dict) else {}
            out_areas.append({
                "id": str(a["id"]), "name": str(a.get("name") or ""),
                "type": str(a.get("type") or "classroom"),
                "people": max(0, int(_num(a.get("people"), 0))),
                "anchor": {"x": _num(anchor.get("x")), "y": _num(anchor.get("y"))},
            })

        out["floors"].append({
            "level": level,
            "name": str(fl.get("name") or f"{level}F"),
            "nodes": out_nodes, "edges": out_edges, "areas": out_areas,
        })
        n_nodes += len(out_nodes)
        n_edges += len(out_edges)
        n_areas += len(out_areas)

    # 校验边端点存在（跨层边允许引用其它层节点，已在全局 node_ids 中）
    for fl in out["floors"]:
        for e in fl["edges"]:
            for end in (e["from"], e["to"]):
                if end not in node_ids:
                    errors.append(f"边端点不存在: {e['from']} -> {e['to']} (缺少 {end})")

    if len({f["level"] for f in out["floors"]}) != len(out["floors"]):
        errors.append("楼层 level 存在重复")

    return {
        "ok": not errors,
        "errors": errors,
        "venue": out,
        "summary": {
            "id": out["id"], "name": out["name"],
            "floors": len(out["floors"]),
            "levels": [f["level"] for f in out["floors"]],
            "nodes": n_nodes, "edges": n_edges, "areas": n_areas,
            "people": sum(a["people"] for f in out["floors"] for a in f["areas"]),
        },
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CASSIE venue 连接器：草稿 → 标准 venue.json")
    ap.add_argument("--in", dest="inp", required=True, help="输入草稿 JSON")
    ap.add_argument("--out", help="输出标准 venue.json（不给则只校验并打印摘要）")
    ap.add_argument("--pretty", action="store_true")
    a = ap.parse_args(argv)

    doc = json.loads(Path(a.inp).read_text(encoding="utf-8"))
    res = convert(doc)
    if a.out and res["ok"]:
        Path(a.out).write_text(json.dumps(res["venue"], ensure_ascii=False, indent=2), encoding="utf-8")
        res["written"] = str(Path(a.out).resolve())
    json.dump(res, sys.stdout, ensure_ascii=False, indent=2 if a.pretty else None)
    sys.stdout.write("\n")
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
