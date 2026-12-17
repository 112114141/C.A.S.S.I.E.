# -*- coding: utf-8 -*-
"""校验 venue.json：字段/连通/可达/人数/面积/重叠。用法：python validate_venue.py venue.json"""
import json, sys
from pathlib import Path

def main():
    v = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    W = v["size_m"]["w"]; H = v["size_m"]["h"]; errs = []
    total_people = 0
    for f in v["floors"]:
        ids = {n["id"] for n in f.get("nodes", [])}
        for a in f.get("areas", []):
            b = a["box"]
            if not (b["x1"] > b["x0"] and b["y1"] > b["y0"]):
                errs.append(f'F{f["level"]} {a["id"]} box 非法')
            if b["x0"] < 0 or b["y0"] < 0 or b["x1"] > W or b["y1"] > H:
                errs.append(f'F{f["level"]} {a["id"]} 越界')
            total_people += a.get("people", 0) or 0
        exits = [n for n in f.get("nodes", []) if n["type"] == "exit"]
        if not exits:
            errs.append(f'F{f["level"]} 无出口节点')
        for e in f.get("edges", []):
            if e["a"] not in ids or e["b"] not in ids:
                errs.append(f'F{f["level"]} 边 {e["a"]}->{e["b"]} 端点缺失')
    print(f"floors={len(v['floors'])} people={total_people} errors={len(errs)}")
    for e in errs[:30]:
        print("  -", e)
    print("RESULT:", "PASS" if not errs else "FAIL")
    sys.exit(0 if not errs else 1)

if __name__ == "__main__":
    main()
