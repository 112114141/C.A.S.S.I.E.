"""由《致远楼全楼层信息汇总》+ 1-4 层疏散图生成 venue_school.json。

数据口径（以 Word 文档为准）：
- 总 12 层；占地约 2125 m² → 建模取 62.5m × 34.0m（=2125 m²）；总高约 45m → 层高 3.75m。
- 主楼梯居中，电梯东西两侧；各层 3 个安全出口（中间+两边楼梯）；1 层另有北门 6、大厅正门 5、东门 1、南门 1，共 13 个门洞。
- 4-10 层布置相同 → 5-10 层按 4 层同构克隆；11-12 层文档未给平面 → 按 4 层克隆并标注 simplified。
- 图纸不含尺寸：门洞按标准门宽 0.9m、容量 90 人/min 标定；走廊 2.4m/150；楼梯 1.8m/100。

运行： python gen_venue_from_plans.py
"""
import json
from pathlib import Path

W, H = 62.5, 34.0          # 62.5 × 34.0 = 2125 m²
FLOOR_H = 3.75             # 45m / 12 层
STAIR_RUN_M = 7.0          # 单层楼梯实际行走长度（两跑 + 休息平台）
WALL = 3.0
N_Y = (18.5, 31.0)         # 北侧房间带
S_Y = (3.0, 15.5)          # 南侧房间带
X0, X1 = 2.0, 60.5         # 房间带东西边界
CORR_Y = 17.0

# 走廊节点（x, 类型）；索引 1/6/11 为西侧楼梯 / 主楼梯 / 东侧楼梯
CORR = [
    (3.0, "corridor"), (6.5, "stair"), (12.0, "corridor"), (18.0, "corridor"),
    (23.0, "corridor"), (28.0, "corridor"), (31.5, "stair"), (35.0, "corridor"),
    (40.0, "corridor"), (45.5, "corridor"), (48.0, "corridor"), (55.0, "stair"),
    (59.5, "corridor"),
]
STAIR_NODES = {1: "stair_w", 6: "stair_main", 11: "stair_e"}

# 房间表：(key, 名称, 类型, 侧, 权重, 人数)
F1 = [
    ("mgmt", "管理室", "office", "N", 1.5, 10),
    ("wc_w", "西卫生间", "restroom", "N", 1.0, 8),
    ("lt6", "第六阶梯教室", "lecture", "N", 5.5, 120),
    ("north_lobby", "北门厅", "corridor", "N", 5.0, 30),
    ("lt11", "第十一阶梯教室", "lecture", "N", 5.5, 120),
    ("monitor", "监控室", "office", "N", 1.5, 6),
    ("wc_e", "东卫生间", "restroom", "N", 1.0, 8),
    ("hall", "报告厅", "hall", "S", 6.0, 240),
    ("he1", "合教一", "classroom", "S", 3.0, 72),
    ("he2", "合教二", "classroom", "S", 3.0, 89),
    ("lobby", "大厅", "lobby", "S", 5.0, 80),
    ("meeting", "会议室", "meeting", "S", 2.5, 30),
    ("guard", "保卫处值班室", "office", "S", 1.5, 10),
]

F2 = [
    ("wc_wn", "男卫生间(西)", "restroom", "N", 1.0, 6),
    ("wc_ww", "女卫生间(西)", "restroom", "N", 1.0, 6),
    ("elev_w", "电梯(西)", "elevator", "N", 1.0, 0),
    ("lt8", "第八阶梯教室", "lecture", "N", 5.5, 120),
    ("lounge", "休息廊", "corridor", "N", 4.0, 20),
    ("lt9", "第九阶梯教室", "lecture", "N", 5.5, 120),
    ("elev_e", "电梯(东)", "elevator", "N", 1.0, 0),
    ("wc_we", "女卫生间(东)", "restroom", "N", 1.0, 6),
    ("wc_en", "男卫生间(东)", "restroom", "N", 1.0, 6),
    ("mm_center", "现代管理实验中心", "lab", "S", 5.0, 40),
    ("mm_room", "现代管理实验中心机房", "lab", "S", 3.0, 30),
    ("biz_office", "管理系工商管理教研室", "office", "S", 3.5, 20),
    ("erp", "ERP实验室", "lab", "S", 5.0, 60),
    ("void_porch", "室外门廊上空", "void", "S", 1.5, 0),
]

F3 = [
    ("wc_wn", "男卫生间(西)", "restroom", "N", 1.0, 6),
    ("wc_ww", "女卫生间(西)", "restroom", "N", 1.0, 6),
    ("elev_w", "电梯(西)", "elevator", "N", 1.0, 0),
    ("r20308", "20308", "classroom", "N", 4.0, 44),
    ("law_office", "文法系法学教研室", "office", "N", 3.0, 20),
    ("r20307", "20307", "classroom", "N", 3.5, 36),
    ("elev_e", "电梯(东)", "elevator", "N", 1.0, 0),
    ("wc_we", "女卫生间(东)", "restroom", "N", 1.0, 6),
    ("wc_en", "男卫生间(东)", "restroom", "N", 1.0, 6),
    ("he6", "合六", "classroom", "S", 2.5, 66),      # Word: 3层为合五/合六
    ("he5", "合五", "classroom", "S", 3.0, 44),
    ("media", "多媒体管理室", "office", "S", 1.5, 10),
    ("archive_lab", "文法系文秘档案实验室", "lab", "S", 4.0, 20),
    ("r20305", "20305", "classroom", "S", 3.0, 36),
    ("lounge", "休息廊", "corridor", "S", 4.0, 20),
    ("r20302", "20302", "classroom", "S", 2.5, 36),
    ("r20301", "20301", "classroom", "S", 2.5, 40),
]

F4 = [
    ("wc_wn", "男卫生间(西)", "restroom", "N", 1.0, 6),
    ("wc_ww", "女卫生间(西)", "restroom", "N", 1.0, 6),
    ("elev_w", "电梯(西)", "elevator", "N", 1.0, 0),
    ("r20408", "20408", "classroom", "N", 3.5, 40),
    ("teachers", "教师休息室", "office", "N", 2.0, 10),
    ("ideology", "文法系思想政治理论课教研室", "office", "N", 3.0, 20),
    ("r20407", "20407", "classroom", "N", 3.5, 44),
    ("elev_e", "电梯(东)", "elevator", "N", 1.0, 0),
    ("wc_we", "女卫生间(东)", "restroom", "N", 1.0, 6),
    ("wc_en", "男卫生间(东)", "restroom", "N", 1.0, 6),
    ("r20406", "20406", "classroom", "S", 3.0, 36),
    ("r20405", "20405", "classroom", "S", 3.0, 40),
    ("r20404", "20404", "classroom", "S", 3.0, 48),
    ("r20403", "20403", "classroom", "S", 3.0, 48),
    ("r20402", "20402", "classroom", "S", 3.0, 36),
    ("r20401", "20401", "classroom", "S", 3.0, 32),
]

F11 = [
    ("wc_wn", "男卫生间(西)", "restroom", "N", 1.0, 4),
    ("wc_ww", "女卫生间(西)", "restroom", "N", 1.0, 4),
    ("elev_w", "电梯(西)", "elevator", "N", 1.0, 0),
    ("r1105", "1105", "classroom", "N", 3.0, 40),
    ("director", "主任室", "office", "N", 1.5, 5),
    ("lit_meeting", "文法系会议室", "meeting", "N", 2.0, 15),
    ("lit_office", "文法系办公室", "office", "N", 2.0, 10),
    ("elev_e", "电梯(东)", "elevator", "N", 1.0, 0),
    ("wc_we", "女卫生间(东)", "restroom", "N", 1.0, 4),
    ("wc_en", "男卫生间(东)", "restroom", "N", 1.0, 4),
    ("speech_lab", "语音实验室", "lab", "S", 3.0, 20),
    ("lit_archive", "文法系资料室", "office", "S", 2.0, 6),
    ("student_mgmt", "学生管理科", "office", "S", 2.0, 8),
    ("legal_aid", "法律援助中心", "office", "S", 2.0, 6),
    ("office_auto_lab", "办公自动化实验室", "lab", "S", 4.0, 25),
    ("lit_office2", "文法系办公室(东)", "office", "S", 2.0, 10),
]

F12 = [
    ("wc_wn", "男卫生间(西)", "restroom", "N", 1.0, 4),
    ("wc_ww", "女卫生间(西)", "restroom", "N", 1.0, 4),
    ("elev_w", "电梯(西)", "elevator", "N", 1.0, 0),
    ("accounting", "会计教研室", "office", "N", 2.0, 8),
    ("marketing", "市场营销教研室", "office", "N", 2.0, 8),
    ("director1", "主任室", "office", "N", 1.5, 4),
    ("mgmt_office", "管理系办公室", "office", "N", 2.0, 10),
    ("deputy", "副主任室", "office", "N", 1.5, 5),
    ("party", "党总支书记室", "office", "N", 1.0, 4),
    ("elev_e", "电梯(东)", "elevator", "N", 1.0, 0),
    ("wc_we", "女卫生间(东)", "restroom", "N", 1.0, 4),
    ("wc_en", "男卫生间(东)", "restroom", "N", 1.0, 4),
    ("mgmt_archive", "管理系资料室", "office", "S", 2.0, 5),
    ("meeting12", "会议室", "meeting", "S", 2.0, 20),
    ("ecommerce", "电子商务教研室", "office", "S", 2.0, 6),
    ("econ_inst", "经济管理研究所", "office", "S", 2.0, 5),
    ("youth_league", "管理系团总支", "office", "S", 2.0, 5),
    ("mgmt_student", "管理系学生管理科", "office", "S", 2.0, 6),
    ("intl_trade", "国际经济与贸易教研室", "office", "S", 2.0, 8),
    ("biz_mgmt", "工商管理教研室", "office", "S", 2.0, 8),
    ("mm_lab12", "现代管理实验中心", "lab", "S", 3.0, 15),
    ("sino_ca", "商务(中加)教学调度室", "office", "S", 2.0, 5),
    ("tourism", "旅游专业办公室", "office", "S", 2.0, 5),
]

FLOOR_ROOMS = {1: F1, 2: F2, 3: F3, 4: F4, 11: F11, 12: F12}
FIRE_LOAD = {1: 8810, 2: 5920, 3: 3360, 4: 4280, 5: 3830, 6: 4280, 7: 4280,
             8: 4360, 9: 4160, 10: 3440, 11: 3440, 12: 6640}

EXITS_1F = [
    ("exit_north", "北门", 31.5, 34.0, 480),      # 6 个安全出口 × 80
    ("exit_main_south", "大厅正门", 43.0, 0.0, 400),  # 5 个 × 80
    ("exit_east", "东门(东侧楼梯旁)", 62.5, 17.0, 80),
    ("exit_south", "南门(合教东侧)", 18.0, 0.0, 80),
]


def _x_ranges(rooms, side):
    """按权重把某一侧房间铺满 [X0, X1]，返回 {key: (x0, x1)}。"""
    subset = [r for r in rooms if r[3] == side]
    total = sum(r[4] for r in subset)
    out = {}
    cur = X0
    for r in subset:
        w = (X1 - X0) * r[4] / total
        out[r[0]] = (round(cur, 2), round(cur + w, 2))
        cur += w
    return out


def build_floor(lv, rooms):
    nodes, edges, areas = [], [], []
    # 走廊骨架
    for i, (x, typ) in enumerate(CORR):
        nid = f"f{lv}_c{i}"
        is_stair = typ == "stair"
        nodes.append({
            "id": nid, "x": x, "y": CORR_Y, "type": "stair" if is_stair else "corridor",
            "to_level": (lv + 1) if (is_stair and lv < 12) else ((lv - 1) if is_stair else None),
        })
        if i > 0:
            px = CORR[i - 1][0]
            edges.append({"from": f"f{lv}_c{i-1}", "to": nid, "length_m": round(x - px, 2),
                          "width_m": 2.4, "capacity": 150})

    # 跨层楼梯竖井
    if lv < 12:
        for i, typ in STAIR_NODES.items():
            edges.append({"from": f"f{lv}_c{i}", "to": f"f{lv+1}_c{i}", "length_m": STAIR_RUN_M,
                          "width_m": 1.8, "capacity": 100, "cross_floor": True})

    xr = {**_x_ranges(rooms, "N"), **_x_ranges(rooms, "S")}
    for key, name, typ, side, wgt, people in rooms:
        x0, x1 = xr[key]
        y0, y1 = N_Y if side == "N" else S_Y
        cx = round((x0 + x1) / 2.0, 2)
        aid = f"f{lv}_{key}"
        areas.append({
            "id": aid, "name": name, "type": typ, "people": people,
            "anchor": {"x": cx, "y": round((y0 + y1) / 2.0, 2)},
            "box": {"x0": x0, "y0": y0, "x1": x1, "y1": y1},
        })
        # 门节点：开向走廊
        dy = N_Y[0] if side == "N" else S_Y[1]
        door = f"f{lv}_d_{key}"
        nodes.append({"id": door, "x": cx, "y": dy, "type": "door"})
        # 连到最近走廊节点
        ci = min(range(len(CORR)), key=lambda i: abs(CORR[i][0] - cx))
        nx = CORR[ci][0]
        edges.append({"from": door, "to": f"f{lv}_c{ci}",
                      "length_m": round(((cx - nx) ** 2 + (dy - CORR_Y) ** 2) ** 0.5, 2),
                      "width_m": 0.9, "capacity": 90})
        # 大空间（阶梯教室/报告厅/大厅/会议室、宽>8m 的教室）按实际再开一门，
        # 避免单门被火封锁后整间失联（真实疏散图亦为双门）
        if typ in ("lecture", "hall", "lobby", "meeting") or (x1 - x0) >= 8.0:
            cx2 = round(x0 + (x1 - x0) * 0.28, 2)
            door2 = f"f{lv}_d2_{key}"
            nodes.append({"id": door2, "x": cx2, "y": dy, "type": "door"})
            ci2 = min(range(len(CORR)), key=lambda i: abs(CORR[i][0] - cx2))
            nx2 = CORR[ci2][0]
            edges.append({"from": door2, "to": f"f{lv}_c{ci2}",
                          "length_m": round(((cx2 - nx2) ** 2 + (dy - CORR_Y) ** 2) ** 0.5, 2),
                          "width_m": 0.9, "capacity": 90})

    # 1 层出口
    if lv == 1:
        nodes.append({"id": "f1_north_lobby_node", "x": 31.5, "y": 24.0, "type": "corridor"})
        edges.append({"from": "exit_north", "to": "f1_north_lobby_node", "length_m": 10.0,
                      "width_m": 4.0, "capacity": 480})
        edges.append({"from": "f1_north_lobby_node", "to": "f1_c6", "length_m": 7.0,
                      "width_m": 4.0, "capacity": 480})
        for eid, ename, ex, ey, cap in EXITS_1F:
            nodes.append({"id": eid, "x": ex, "y": ey, "type": "exit", "capacity_per_min": cap})
            if eid == "exit_north":
                continue
            ci = min(range(len(CORR)), key=lambda i: (CORR[i][0] - ex) ** 2 + (CORR_Y - ey) ** 2)
            nx = CORR[ci][0]
            edges.append({"from": eid, "to": f"f1_c{ci}",
                          "length_m": round(((ex - nx) ** 2 + (ey - CORR_Y) ** 2) ** 0.5, 2),
                          "width_m": 2.4, "capacity": cap})

    return nodes, edges, areas


def main():
    floors = []
    for lv in range(1, 13):
        if lv <= 4:
            rooms, detail, simplified = FLOOR_ROOMS[lv], "detailed", False
            note = "按 1-4 层疏散图 + Word 文档精建"
        elif lv <= 10:
            rooms, detail, simplified = F4, "same_as_4f", False
            note = "Word 文档：4-10 层布置相同，按 4 层同构"
        elif lv == 11:
            rooms, detail, simplified = F11, "simplified", True
            note = "无平面图，按房间清单+4层构造近似，标注简化层"
        else:
            rooms, detail, simplified = F12, "simplified", True
            note = "无平面图，按房间清单+4层构造近似，标注简化层"
        nodes, edges, areas = build_floor(lv, rooms)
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
        "note": ("依据《致远楼全楼层信息汇总》与 1-4 层安全疏散示意图整理：总 12 层，"
                 "占地约 2125 m²、总高约 45 m（层高 3.75m）；主楼梯居中、电梯东西两侧；"
                 "1-4 层精建，5-10 层按文档同构，11-12 层为简化层。图纸无尺寸，"
                 "按标准门宽 0.9m 标定，几何为拓扑近似（±5%）。"),
        "source": {
            "doc": "致远楼全楼层信息汇总.docx", "plans": ["1F.png", "2F.png", "3F.png", "4F.png"],
            "calibration": "door_width_0.9m", "area_m2": 2125, "height_m": 45,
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