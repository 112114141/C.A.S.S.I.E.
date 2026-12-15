"""按《致远楼全楼层信息汇总》+ 1–4 层安全疏散示意图生成 venue_school.json。

几何口径（2026-12-10 二次核对图纸后重写）：
- 总 12 层；占地约 2125 m² → 62.5m × 34.0m；总高约 45m → 层高 3.75m。
- 每层由「房间带 + 走廊带」交替堆叠：1F/2F/3F 为 3 条房间带（北排 / 中间排 / 南排），
  4F 为 2 条房间带，5–10 层同构 4F，11–12 层简化。房间带内按权重横向铺满，宽窄为近似。
- 房间名、所在带、左右顺序按 1–4 层疏散图逐张 OCR + 视觉核读；图纸无尺寸，
  仍按标准门宽 0.9m 标定，几何为拓扑近似。
- 3F 图上南排为「合四 | 合三 | 多媒体管理室」，1F 北排为「第六阶梯教室 | 北门 | 第七阶梯教室」，
  已按图（此前按 Word 取「合五/合六」「第十一阶梯教室」的错误作废）。

运行：python gen_venue_from_plans.py
"""
import json
from pathlib import Path

W, H = 62.5, 34.0          # 62.5 × 34.0 = 2125 m²
FLOOR_H = 3.75             # 45m / 12 层
STAIR_RUN_M = 7.0          # 单层楼梯实际行走长度（两跑 + 休息平台）
WALL = 3.0
X0, X1 = 2.0, 60.5         # 房间带东西边界

CORR_X = [3.0, 6.5, 12.0, 18.0, 23.0, 28.0, 31.5, 35.0, 40.0, 45.5, 48.0, 55.0, 59.5]
STAIR_X = {6.5: "stair_w", 31.5: "stair_main", 55.0: "stair_e"}
CORR_W, CORR_CAP = 2.4, 150
STAIR_W, STAIR_CAP = 1.8, 100

# 房间：(key, 名称, 类型, 权重, 人数)
N1 = [("lt6", "第六阶梯教室", "lecture", 5.5, 120),
      ("north_lobby", "北门厅", "corridor", 4.0, 30),
      ("lt7", "第七阶梯教室", "lecture", 5.5, 120)]
M1 = [("hall", "报告厅", "hall", 6.0, 240),
      ("elev_w", "电梯(西)", "elevator", 1.0, 0),
      ("mgmt", "管理室", "office", 1.5, 10),
      ("central_lobby", "中央门厅", "corridor", 3.0, 80),
      ("wc_w", "女卫生间(西)", "restroom", 1.0, 8),
      ("wc_wn", "男卫生间(西)", "restroom", 1.0, 8),
      ("elev_e", "电梯(东)", "elevator", 1.0, 0),
      ("monitor", "监控室", "office", 1.5, 6),
      ("guard", "门卫值班室", "office", 1.5, 10)]
S1 = [("he2", "合教二", "classroom", 3.0, 89),
      ("he1", "合教一", "classroom", 3.0, 72),
      ("south_lobby", "南门厅", "corridor", 2.5, 40),
      ("wc_s_w", "女卫生间(南)", "restroom", 0.8, 4),
      ("wc_s_m", "男卫生间(南)", "restroom", 0.8, 4),
      ("glass_door", "玻璃门(非出口)", "door_area", 2.0, 10),
      ("meeting", "会议室", "meeting", 2.5, 30)]

N2 = [("lt8", "第八阶梯教室", "lecture", 5.5, 120),
      ("lt9", "第九阶梯教室", "lecture", 5.5, 120)]
M2 = [("wc_wn", "男卫生间(西)", "restroom", 1.0, 6),
      ("wc_ww", "女卫生间(西)", "restroom", 1.0, 6),
      ("elev_w", "电梯(西)", "elevator", 1.0, 0),
      ("mm_center", "现代管理实验中心", "lab", 4.0, 40),
      ("mm_room", "现代管理实验中心机房", "lab", 3.0, 30),
      ("wc_we", "女卫生间(东)", "restroom", 1.0, 6),
      ("wc_en", "男卫生间(东)", "restroom", 1.0, 6),
      ("elev_e", "电梯(东)", "elevator", 1.0, 0),
      ("biz_office", "管理系工商管理教研室", "office", 3.0, 20)]
S2 = [("he4", "合四", "classroom", 3.0, 66),
      ("he3", "合三", "classroom", 3.0, 44),
      ("lounge", "休息廊", "corridor", 2.5, 20),
      ("void_porch", "室外门廊上空", "void", 2.0, 0),
      ("erp", "ERP实验室", "lab", 4.5, 60)]

N3 = [("wc_wn", "男卫生间(西)", "restroom", 1.0, 6),
      ("wc_ww", "女卫生间(西)", "restroom", 1.0, 6),
      ("elev_w", "电梯(西)", "elevator", 1.0, 0),
      ("r20308", "20308", "classroom", 4.0, 44),
      ("law_office", "文法系法学教研室", "office", 3.0, 20),
      ("r20307", "20307", "classroom", 3.5, 36),
      ("elev_e", "电梯(东)", "elevator", 1.0, 0),
      ("wc_we", "女卫生间(东)", "restroom", 1.0, 6),
      ("wc_en", "男卫生间(东)", "restroom", 1.0, 6)]
M3 = [("archive_lab", "文法系文秘档案实验室", "lab", 4.0, 20),
      ("r20305", "20305", "classroom", 3.0, 36),
      ("lounge", "休息廊", "corridor", 3.0, 20),
      ("r20302", "20302", "classroom", 2.5, 36),
      ("r20301", "20301", "classroom", 2.5, 40)]
S3 = [("he4", "合四", "classroom", 3.0, 66),
      ("he3", "合三", "classroom", 3.0, 44),
      ("media", "多媒体管理室", "office", 2.0, 10),
      ("void_s", "室外平台", "void", 2.0, 0)]

N4 = [("wc_wn", "男卫生间(西)", "restroom", 1.0, 6),
      ("wc_ww", "女卫生间(西)", "restroom", 1.0, 6),
      ("elev_w", "电梯(西)", "elevator", 1.0, 0),
      ("r20408", "20408", "classroom", 3.5, 40),
      ("teachers", "教师休息室", "office", 2.0, 10),
      ("ideology", "文法系思想政治理论课教研室", "office", 3.0, 20),
      ("r20407", "20407", "classroom", 3.5, 44),
      ("elev_e", "电梯(东)", "elevator", 1.0, 0),
      ("wc_we", "女卫生间(东)", "restroom", 1.0, 6),
      ("wc_en", "男卫生间(东)", "restroom", 1.0, 6)]
S4 = [("r20406", "20406", "classroom", 3.0, 36),
      ("r20405", "20405", "classroom", 3.0, 40),
      ("r20404", "20404", "classroom", 3.0, 48),
      ("r20403", "20403", "classroom", 3.0, 48),
      ("r20402", "20402", "classroom", 3.0, 36),
      ("r20401", "20401", "classroom", 3.0, 32)]

F11N = [("wc_wn", "男卫生间(西)", "restroom", 1.0, 4),
        ("wc_ww", "女卫生间(西)", "restroom", 1.0, 4),
        ("elev_w", "电梯(西)", "elevator", 1.0, 0),
        ("r21105", "21105", "classroom", 3.0, 40),   # 按 2+楼层(2位)+房号 规则补全（原 Word 清单写 1105）
        ("director", "主任室", "office", 1.5, 5),
        ("lit_meeting", "文法系会议室", "meeting", 2.0, 15),
        ("lit_office", "文法系办公室", "office", 2.0, 10),
        ("elev_e", "电梯(东)", "elevator", 1.0, 0),
        ("wc_we", "女卫生间(东)", "restroom", 1.0, 4),
        ("wc_en", "男卫生间(东)", "restroom", 1.0, 4)]
F11S = [("speech_lab", "语音实验室", "lab", 3.0, 20),
        ("lit_archive", "文法系资料室", "office", 2.0, 6),
        ("student_mgmt", "学生管理科", "office", 2.0, 8),
        ("legal_aid", "法律援助中心", "office", 2.0, 6),
        ("office_auto_lab", "办公自动化实验室", "lab", 4.0, 25),
        ("lit_office2", "文法系办公室(东)", "office", 2.0, 10)]

F12N = [("wc_wn", "男卫生间(西)", "restroom", 1.0, 4),
        ("wc_ww", "女卫生间(西)", "restroom", 1.0, 4),
        ("elev_w", "电梯(西)", "elevator", 1.0, 0),
        ("accounting", "会计教研室", "office", 2.0, 8),
        ("marketing", "市场营销教研室", "office", 2.0, 8),
        ("director1", "主任室", "office", 1.5, 4),
        ("mgmt_office", "管理系办公室", "office", 2.0, 10),
        ("deputy", "副主任室", "office", 1.5, 5),
        ("party", "党总支书记室", "office", 1.0, 4),
        ("elev_e", "电梯(东)", "elevator", 1.0, 0),
        ("wc_we", "女卫生间(东)", "restroom", 1.0, 4),
        ("wc_en", "男卫生间(东)", "restroom", 1.0, 4)]
F12S = [("mgmt_archive", "管理系资料室", "office", 2.0, 5),
        ("meeting12", "会议室", "meeting", 2.0, 20),
        ("ecommerce", "电子商务教研室", "office", 2.0, 6),
        ("econ_inst", "经济管理研究所", "office", 2.0, 5),
        ("youth_league", "管理系团总支", "office", 2.0, 5),
        ("mgmt_student", "管理系学生管理科", "office", 2.0, 6),
        ("intl_trade", "国际经济与贸易教研室", "office", 2.0, 8),
        ("biz_mgmt", "工商管理教研室", "office", 2.0, 8),
        ("mm_lab12", "现代管理实验中心", "lab", 3.0, 15),
        ("sino_ca", "商务(中加)教学调度室", "office", 2.0, 5),
        ("tourism", "旅游专业办公室", "office", 2.0, 5)]

# 每层 = 房间带 / 走廊带 交替：("rooms"|"corr", y0, y1, 房间列表)
ROWS = {
    1: [("rooms", 25.0, 31.0, N1), ("corr", 22.0, 25.0, None),
        ("rooms", 16.0, 22.0, M1), ("corr", 13.0, 16.0, None),
        ("rooms", 6.0, 13.0, S1)],
    2: [("rooms", 25.0, 31.0, N2), ("corr", 22.0, 25.0, None),
        ("rooms", 16.0, 22.0, M2), ("corr", 13.0, 16.0, None),
        ("rooms", 6.0, 13.0, S2)],
    3: [("rooms", 25.0, 31.0, N3), ("corr", 22.0, 25.0, None),
        ("rooms", 16.0, 22.0, M3), ("corr", 13.0, 16.0, None),
        ("rooms", 6.0, 13.0, S3)],
    4: [("rooms", 18.5, 31.0, N4), ("corr", 15.5, 18.5, None),
        ("rooms", 3.0, 15.5, S4)],
    11: [("rooms", 18.5, 31.0, F11N), ("corr", 15.5, 18.5, None),
         ("rooms", 3.0, 15.5, F11S)],
    12: [("rooms", 18.5, 31.0, F12N), ("corr", 15.5, 18.5, None),
         ("rooms", 3.0, 15.5, F12S)],
}
def _renumber_4f_rows(lv):
    """5–10 层与 4 层同构，但房间号要按楼层改：20408 → 20{lv}08（如 5F: 20508，10F: 21008）。"""
    out = []
    for kind, y0, y1, items in ROWS[4]:
        if kind != "rooms" or not items:
            out.append((kind, y0, y1, items))
            continue
        new_items = []
        for key, name, typ, wgt, people in items:
            if name.isdigit() and len(name) == 5 and name.startswith("204"):
                suffix = name[-2:]
                new_name = f"2{lv:02d}{suffix}"
                new_items.append((f"r{new_name}", new_name, typ, wgt, people))
            else:
                new_items.append((key, name, typ, wgt, people))
        out.append(("rooms", y0, y1, new_items))
    return out


for _lv in (5, 6, 7, 8, 9, 10):
    ROWS[_lv] = _renumber_4f_rows(_lv)

FIRE_LOAD = {1: 8810, 2: 5920, 3: 3360, 4: 4280, 5: 3830, 6: 4280, 7: 4280,
             8: 4360, 9: 4160, 10: 3440, 11: 3440, 12: 6640}

EXITS_1F = [
    ("exit_north", "北门", 31.5, 34.0, 480),          # 6 个安全出口 × 80
    ("exit_main_south", "大厅正门", 43.0, 0.0, 400),  # 5 个 × 80
    ("exit_east", "东门", 62.5, 23.5, 80),
    ("exit_south", "南门", 26.0, 0.0, 80),
]


def _row_ranges(rooms):
    """按权重把房间带铺满 [X0, X1]，返回 {key: (x0, x1)}。"""
    total = sum(r[3] for r in rooms)
    out, cur = {}, X0
    for r in rooms:
        w = (X1 - X0) * r[3] / total
        out[r[0]] = (round(cur, 2), round(cur + w, 2))
        cur += w
    return out


def build_floor(lv, rows):
    nodes, edges, areas = [], [], []
    corr_rows = []          # [(row_index, y_center)]

    for ri, (kind, y0, y1, items) in enumerate(rows):
        if kind != "corr":
            continue
        cy = round((y0 + y1) / 2.0, 2)
        corr_rows.append((ri, cy))
        for i, x in enumerate(CORR_X):
            is_stair = x in STAIR_X
            nodes.append({
                "id": f"f{lv}_r{ri}_c{i}", "x": x, "y": cy,
                "type": "stair" if is_stair else "corridor",
                "to_level": ((lv + 1) if (is_stair and lv < 12) else
                             ((lv - 1) if is_stair else None)),
            })
            if i > 0:
                px = CORR_X[i - 1]
                edges.append({"from": f"f{lv}_r{ri}_c{i-1}", "to": f"f{lv}_r{ri}_c{i}",
                              "length_m": round(x - px, 2),
                              "width_m": CORR_W, "capacity": CORR_CAP})

    # 同层两条走廊之间竖向连通（楼梯与中部）
    for (ria, cya), (rib, cyb) in zip(corr_rows, corr_rows[1:]):
        for i, x in enumerate(CORR_X):
            if x not in STAIR_X:
                continue
            edges.append({"from": f"f{lv}_r{ria}_c{i}", "to": f"f{lv}_r{rib}_c{i}",
                          "length_m": round(abs(cya - cyb), 2),
                          "width_m": STAIR_W, "capacity": STAIR_CAP})

    # 跨层楼梯：走廊带 0 上的楼梯节点连到上一层同位置
    if lv < 12 and corr_rows:
        ri0 = corr_rows[0][0]
        for i, x in enumerate(CORR_X):
            if x in STAIR_X:
                edges.append({"from": f"f{lv}_r{ri0}_c{i}", "to": f"f{lv+1}_r{ri0}_c{i}",
                              "length_m": STAIR_RUN_M, "width_m": STAIR_W,
                              "capacity": STAIR_CAP, "cross_floor": True})

    for ri, (kind, y0, y1, items) in enumerate(rows):
        if kind != "rooms":
            continue
        xr = _row_ranges(items)
        above = next(((r, c) for r, c in corr_rows if r < ri), None)
        below = next(((r, c) for r, c in corr_rows if r > ri), None)
        for key, name, typ, wgt, people in items:
            x0, x1 = xr[key]
            cx = round((x0 + x1) / 2.0, 2)
            areas.append({
                "id": f"f{lv}_{key}", "name": name, "type": typ, "people": people,
                "anchor": {"x": cx, "y": round((y0 + y1) / 2.0, 2)},
                "box": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
            })
            if typ == "void":
                continue
            # 门开向较近的走廊
            cands = []
            if above:
                cands.append((abs(y1 - above[1]), y1, above))
            if below:
                cands.append((abs(y0 - below[1]), y0, below))
            if not cands:
                continue
            dy, (crow, ccy) = cands[0][1], cands[0][2]
            door = f"f{lv}_d_{key}"
            nodes.append({"id": door, "x": cx, "y": dy, "type": "door"})
            ci = min(range(len(CORR_X)), key=lambda i: abs(CORR_X[i] - cx))
            edges.append({"from": door, "to": f"f{lv}_r{crow}_c{ci}",
                          "length_m": round(((cx - CORR_X[ci]) ** 2 + (dy - ccy) ** 2) ** 0.5, 2),
                          "width_m": 0.9, "capacity": 90})
            # 大空间按真实疏散图再开一门
            if typ in ("lecture", "hall", "meeting", "corridor", "door_area") or (x1 - x0) >= 8.0:
                cx2 = round(x0 + (x1 - x0) * 0.28, 2)
                door2 = f"f{lv}_d2_{key}"
                nodes.append({"id": door2, "x": cx2, "y": dy, "type": "door"})
                ci2 = min(range(len(CORR_X)), key=lambda i: abs(CORR_X[i] - cx2))
                edges.append({"from": door2, "to": f"f{lv}_r{crow}_c{ci2}",
                              "length_m": round(((cx2 - CORR_X[ci2]) ** 2 + (dy - ccy) ** 2) ** 0.5, 2),
                              "width_m": 0.9, "capacity": 90})

    # 1 层出口：挂到最近的走廊节点
    if lv == 1:
        for eid, ename, ex, ey, cap in EXITS_1F:
            nodes.append({"id": eid, "x": ex, "y": ey, "type": "exit",
                          "capacity_per_min": cap, "name": ename})
            ci = min(range(len(CORR_X)), key=lambda i: abs(CORR_X[i] - ex))
            crow, ccy = min(corr_rows, key=lambda rc: abs(rc[1] - ey))
            edges.append({"from": eid, "to": f"f1_r{crow}_c{ci}",
                          "length_m": round(((ex - CORR_X[ci]) ** 2 + (ey - ccy) ** 2) ** 0.5, 2),
                          "width_m": CORR_W, "capacity": cap})

    return nodes, edges, areas


def main():
    floors = []
    for lv in range(1, 13):
        if lv <= 4:
            detail, simplified = "detailed", False
            note = "按 1–4 层疏散图逐带核读精建（北排 / 中间排 / 南排）"
        elif lv <= 10:
            detail, simplified = "same_as_4f", False
            note = "Word：4–10 层布置相同，按 4 层同构"
        else:
            detail, simplified = "simplified", True
            note = "无平面图，按房间清单 + 4 层构造近似"
        nodes, edges, areas = build_floor(lv, ROWS[lv])
        floors.append({
            "level": lv, "name": f"{lv}层", "height_m": FLOOR_H,
            "size_m": {"w": W, "h": H}, "wall_height_m": WALL,
            "detail_level": detail, "simplified": simplified, "detail_note": note,
            "fire_load_kg": FIRE_LOAD[lv],
            "nodes": nodes, "edges": edges, "areas": areas, "hazards": [],
        })

    venue = {
        "id": "venue_school",
        "name": "应急管理大学致远楼",
        "note": ("依据《致远楼全楼层信息汇总》与 1–4 层安全疏散示意图整理：总 12 层，"
                 "占地约 2125 m²、总高约 45 m（层高 3.75m）；主楼梯居中、东西两侧各一部；"
                 "1–4 层按图精建（1F/2F/3F 三条房间带、4F 两条），5–10 层同构 4F，"
                 "11–12 层为简化层。图纸无尺寸，按标准门宽 0.9m 标定，几何为拓扑近似。"),
        "source": {
            "doc": "致远楼全楼层信息汇总.docx",
            "plans": ["1F.png", "2F.png", "3F.png", "4F.png"],
            "calibration": "door_width_0.9m", "area_m2": 2125, "height_m": 45,
            "layout_source": "1–4F 疏散图逐张 OCR + 视觉核读（房间名 / 所在带 / 左右顺序）",
        },
        "size_m": {"w": W, "h": H},
        "floors": floors,
    }

    out = Path(__file__).with_name("venue_school.json")
    out.write_text(json.dumps(venue, ensure_ascii=False, indent=2), encoding="utf-8")
    tn = sum(len(f["nodes"]) for f in floors)
    te = sum(len(f["edges"]) for f in floors)
    ta = sum(len(f["areas"]) for f in floors)
    tp = sum(a["people"] for f in floors for a in f["areas"])
    print(f"wrote {out}")
    print(f"floors={len(floors)} nodes={tn} edges={te} areas={ta} people={tp}")


if __name__ == "__main__":
    main()