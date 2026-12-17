# -*- coding: utf-8 -*-
"""从 rooms.json 生成 venue.json（拓扑近似版）。用法：
  python gen_venue_template.py rooms.json venue.json
rooms.json 形如：
  {"id":"venue_x","name":"某楼","size_m":{"w":60,"h":30},"floor_height":3.6,
   "floors":[{"level":1,"rooms":[{"name":"101教室","type":"classroom","people":50,"band":"north"},...],
              "exits":[{"id":"exit_north","x":30,"y":30,"capacity_per_min":480}],
              "stairs":[{"id":"stair_west","x":4,"y":15}]}]}
band ∈ north/middle/south，按带分配 y 区间；房间在该带内按顺序均分 x。
"""
import json, sys
from pathlib import Path

def build_floor(fl, W, H):
    rooms = fl.get("rooms", [])
    bands = {"north": (0.68, 0.95), "middle": (0.40, 0.60), "south": (0.06, 0.32)}
    areas = []
    for i, r in enumerate(rooms):
        y0f, y1f = bands.get(r.get("band", "middle"), bands["middle"])
        x0 = 0.05 * W; x1 = 0.95 * W
        n = max(1, sum(1 for x in rooms if x.get("band") == r.get("band")))
        idx = sum(1 for x in rooms[:i] if x.get("band") == r.get("band"))
        w = (x1 - x0) / n
        areas.append({"id": f'{fl["level"]}F_r{i+1:03d}', "name": r.get("name", f"房间{i+1}"),
                      "type": r.get("type", "classroom"), "people": r.get("people", 0),
                      "box": {"x0": round(x0 + idx*w, 2), "y0": round(y0f*H, 2),
                              "x1": round(x0 + (idx+1)*w - 0.4, 2), "y1": round(y1f*H, 2)},
                      "anchor": {"x": round(x0 + (idx+0.5)*w, 2), "y": round((y0f+y1f)/2*H, 2)}})
    nodes = [{"id": e["id"], "type": "exit", "x": e["x"], "y": e["y"], "capacity_per_min": e.get("capacity_per_min", 100)}
             for e in fl.get("exits", [])]
    nodes += [{"id": s["id"], "type": "stair", "x": s["x"], "y": s["y"]} for s in fl.get("stairs", [])]
    # 每个房间生成一个锚点节点，作为图里可达的端点（否则 edges 端点缺失）
    nodes += [{"id": a["id"], "type": "area", "x": a["anchor"]["x"], "y": a["anchor"]["y"]} for a in areas]
    # 简化连通：每个房间锚点连最近出口/楼梯
    edges = []
    terminals = [n for n in nodes if n["type"] in ("exit", "stair")]
    for a in areas:
        best = min(terminals, key=lambda nd: (nd["x"]-a["anchor"]["x"])**2 + (nd["y"]-a["anchor"]["y"])**2, default=None)
        if best:
            d = ((best["x"]-a["anchor"]["x"])**2 + (best["y"]-a["anchor"]["y"])**2) ** 0.5
            edges.append({"a": a["id"], "b": best["id"], "length_m": round(d, 2)})
    return {"level": fl["level"], "name": fl.get("name", f'{fl["level"]}F'),
            "height_m": fl.get("height_m", 3.6), "detail_level": fl.get("detail_level", "detailed"),
            "size_m": {"w": W, "h": H}, "nodes": nodes, "edges": edges, "areas": areas, "hazards": []}

def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    spec = json.loads(src.read_text(encoding="utf-8"))
    W = spec["size_m"]["w"]; H = spec["size_m"]["h"]
    venue = {"id": spec.get("id", "venue_custom"), "name": spec.get("name", "未命名建筑"),
             "size_m": spec["size_m"], "floors": [build_floor(f, W, H) for f in spec["floors"]]}
    dst.write_text(json.dumps(venue, ensure_ascii=False, indent=2), encoding="utf-8")
    print("wrote", dst, "floors=", len(venue["floors"]),
          "areas=", sum(len(f["areas"]) for f in venue["floors"]))

if __name__ == "__main__":
    main()
