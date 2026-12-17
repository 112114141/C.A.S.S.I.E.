"""决策流水线的计算内核（Day6）：把 1–5 步的算法计算从编排里抽出来。

为什么要抽：Day6 起这些步骤既可能由 openjiuwen ReActAgent 通过工具调用触发，
也可能由 WorkflowAgent 组件节点顺序触发，还可能 LLM 完全不可用走规则路径。
三种引擎必须共用同一套算法实现，保证同一输入得到同一组数值（评委可复算）。

约定：每个 step_* 方法只做纯计算 + 记缓存，不产生 UI 副作用；
轨迹与步骤号由调用方（agents/trace.py / orchestrator）负责。
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from .graph import compute_routes
from .risk_rules import evaluate_risk
from .split_flow import build_plans
from .threat_model import compute_threat
from .venue import Venue, load_venue

TYPE_CN = {"fire": "火灾", "panic": "拥挤踩踏风险", "gas": "有毒气体泄漏",
           "explosion": "爆炸", "chemical": "化学品泄漏"}

EXIT_CN = {"exit_north": "北门", "exit_main_south": "大厅正门",
           "exit_east": "东门", "exit_south": "南门"}


def window_of(floor: int, total: int = 12) -> List[int]:
    return [f for f in (floor - 1, floor, floor + 1) if 1 <= f <= total]


def exit_name(exit_id: str) -> str:
    return EXIT_CN.get(exit_id, exit_id)


class DecisionRun:
    """一次事件的决策上下文：入参归一化 + 五步算法结果缓存。"""

    def __init__(self, payload: Dict[str, Any], venue: Optional[Venue] = None) -> None:
        self.payload = dict(payload)
        self.venue = venue or load_venue()
        p = self.payload
        self.floor = int(p.get("floor", 1))
        self.hz: Dict[str, Any] = {
            "floor": self.floor,
            "x": float(p.get("x", 0.0)),
            "y": float(p.get("y", 0.0)),
            "type": p.get("type", "fire"),
            "severity": float(p.get("severity", 0.5)),
            "development_speed": float(p.get("development_speed", 0.2)),
        }
        self.crowd = float(p.get("crowd_scale", 1.0))
        floors = p.get("floors") or window_of(self.floor, len(self.venue.floors))
        self.win = [int(f) for f in floors if 1 <= int(f) <= len(self.venue.floors)] or [self.floor]
        self.room = self._nearest_room_name(self.floor, self.hz["x"], self.hz["y"])
        self.type_cn = TYPE_CN.get(self.hz["type"], self.hz["type"])

        # 各步骤结果（None = 尚未计算）
        self.perception_obs: Optional[dict] = None
        self.threat_info: Optional[dict] = None
        self.routes_obs: Optional[dict] = None
        self.plans: Optional[dict] = None
        self.risk_info: Optional[dict] = None
        self.realtime_info: Optional[dict] = None
        self.people = 0.0
        self.nearest_exit_m = 0.0
        self.done: List[str] = []

    # ---------------- 内部工具 ----------------

    def _nearest_room_name(self, floor: int, x: float, y: float) -> str:
        best, best_d = f"{floor}层", float("inf")
        for a in self.venue.areas:
            if a.floor != floor:
                continue
            d = ((a.anchor[0] - x) ** 2 + (a.anchor[1] - y) ** 2) ** 0.5
            if d < best_d:
                best_d, best = d, a.name
        return best

    def _mark(self, name: str) -> None:
        if name not in self.done:
            self.done.append(name)

    # ---------------- 五步算法 ----------------

    def step_perception(self) -> dict:
        if self.perception_obs is not None:
            return self.perception_obs
        venue = self.venue
        floors = [f for f in venue.floors if f["level"] in self.win]
        self.people = sum(a["people"] for f in floors for a in f["areas"])
        exits = [{"id": e.id, "capacity_per_min": e.capacity_per_min} for e in venue.exits()]
        self.perception_obs = {
            "venue": venue.name, "floors": self.win,
            "areas": sum(len(f["areas"]) for f in floors),
            "people": self.people, "exits": exits, "hazard_room": self.room,
        }
        self._mark("perception")
        return self.perception_obs

    def step_threat(self) -> dict:
        if self.threat_info is not None:
            return self.threat_info
        th = compute_threat(self.hz, self.venue)
        self.threat_info = {
            "radius": round(th["radius"], 2),
            "affected_nodes": len(th["affected_nodes"]),
            "exposed_people": round(th["exposed_people"], 1),
            "hazard_type": th.get("hazard_type"),
            "profile": th.get("profile"),
            "r0": th.get("r0"),
        }
        self._mark("threat")
        return self.threat_info

    def step_routes(self) -> dict:
        if self.routes_obs is not None:
            return self.routes_obs
        routes = compute_routes(self.venue, self.hz, self.crowd, self.win)
        no_route = [aid for aid, r in routes.items() if not r["routes"]]
        sample = []
        for _aid, r in routes.items():
            if r["routes"]:
                best = r["routes"][0]
                sample.append({"area": r["area_id"], "floor": r["floor"],
                               "exit": best["exit_id"], "time_min": round(best["time_min"], 2)})
        sample.sort(key=lambda s: -s["time_min"])
        self.routes_obs = {"areas": len(routes), "routed": len(routes) - len(no_route),
                           "blocked_areas": no_route, "slowest": sample[:3]}
        self._mark("routes")
        return self.routes_obs

    def step_flow(self) -> dict:
        if self.plans is not None:
            return self.plans
        plans = build_plans(self.venue, self.hz, self.crowd, self.win)
        main = plans["main"]
        self.plans = plans
        self.routes_obs = self.routes_obs or self.step_routes()
        self._mark("flow")
        return {"initial_max_utilization": round(plans["initial_max_utilization"], 3),
                "main_max_utilization": round(main["max_utilization"], 3),
                "alt1": round(plans["alt1"]["max_utilization"], 3),
                "alt2": round(plans["alt2"]["max_utilization"], 3),
                "est_total_time_min": round(main["est_total_time_min"], 2),
                "exit_utilization": {k: round(v, 3) for k, v in main["exit_utilization"].items()}}

    def step_realtime(self) -> dict:
        """实时人流分流（Agent 的第 6 个工具）：时间推进 + 拥堵反馈再分配。"""
        if self.realtime_info is not None:
            return self.realtime_info
        from .realtime import simulate

        if not self.plans or self.plans.get("main") is None:
            self.step_flow()
        res = simulate(self.venue, self.hz, crowd_scale=self.crowd, floors=self.win, step_s=30)
        self.realtime_info = {
            "summary": res["summary"],
            "frames": res["frames"],
            "reassignments": res["reassignments"],
        }
        return self.realtime_info

    def step_risk(self) -> dict:
        if self.risk_info is not None:
            return self.risk_info
        if self.perception_obs is None:
            self.step_perception()
        if self.threat_info is None:
            self.step_threat()
        venue = self.venue
        floors = [f for f in venue.floors if f["level"] in self.win]
        # 最近"安全出口"口径：本层有 exit 节点（1F 的门）按门算；上层按本层楼梯口算
        egress = [n for n in venue.nodes.values() if n.floor == self.floor and n.type == "exit"]
        if not egress:
            egress = [n for n in venue.nodes.values() if n.floor == self.floor and n.type == "stair"]
        nearest_exit = min((((n.x - self.hz["x"]) ** 2 + (n.y - self.hz["y"]) ** 2) ** 0.5)
                           for n in egress) if egress else 30.0
        density = self.people / (len(floors) * 2125.0) if floors else 0.0
        exposed_ratio = min(1.0, self.threat_info["exposed_people"] / max(1.0, self.people))
        risk = evaluate_risk(self.hz["severity"], min(1.0, density / 1.0), exposed_ratio,
                             min(1.0, nearest_exit / 50.0),
                             crowd_density=density, nearest_exit_dist_m=nearest_exit,
                             hazard_type=self.hz.get("type"))
        self.nearest_exit_m = nearest_exit
        self.risk_info = {"level": risk["level"], "score": round(risk["score"], 3),
                          "hazard_type": self.hz.get("type"),
                          "confidence": risk["confidence"],
                          "confidence_pct": risk["confidence_pct"],
                          "nearest_exit_m": round(nearest_exit, 1),
                          "rules": risk["triggered_rules"],
                          "crowd_density": round(density, 2)}
        self._mark("risk")
        return self.risk_info

    # ---------------- 文案（规则模板；LLM 只可能改写语气，不改数值） ----------------

    def broadcast_text(self, plan_id: str = "main") -> str:
        self.ensure_all()
        main = self.plans.get(plan_id) or self.plans["main"]
        exits_used: List[str] = []
        for r in main.get("routes", []):
            nm = exit_name(r["exit_id"])
            if nm not in exits_used:
                exits_used.append(nm)
        floors_cn = "、".join(f"{f}层" for f in self.win)
        exit_txt = "、".join(exits_used) if exits_used else "就近安全出口"
        guide = {
            "fire": ("弯腰低姿、湿毛巾捂口鼻，禁止返回取物；"
                     "其余楼层保持原地、关闭防火门，等待进一步指令。"),
            "gas": ("立即向上风向/侧向撤离，佩戴防毒面具或湿毛巾捂口鼻；关闭门窗、切断气源，"
                    "严禁开关电器与使用明火，禁止进入低洼与下风区域；其余楼层关门闭窗待援。"),
            "chemical": ("远离泄漏源、向上风向撤离，避免皮肤接触与吸入，脱去污染衣物；"
                         "禁止进入排水沟与低洼处，封控下风区域；其余楼层关门闭窗待援。"),
            "explosion": ("远离玻璃幕墙与外墙，防范二次爆炸与坠物，沿承重结构内侧低姿快速撤离；"
                          "其余楼层避开门窗待援。"),
            "panic": ("停止拥挤、保持间距，听从引导单向疏散，严禁逆行或弯腰捡拾物品；"
                      "前方有人跌倒时大声示警并护住头部；其余楼层停止涌入。"),
        }
        tip = guide.get(str(self.hz.get("type", "fire")), guide["fire"])
        elev = "本楼电梯已封锁，禁止乘坐电梯，请沿安全楼梯有序撤离；"
        return (f"【CASSIE 应急广播】{self.venue.name}{self.floor}层{self.room}发生{self.type_cn}，"
                f"危险半径约 {self.threat_info['radius']:.0f}m。"
                f"{floors_cn}人员请立即沿疏散指示从{exit_txt}有序撤离：{elev}{tip}"
                f"（风险等级：{self.risk_info['level']}，"
                f"预计疏散 {main.get('est_total_time_min', 0):.1f} 分钟）")

    def explain_text(self, plan_id: str = "main") -> str:
        from . import memory

        self.ensure_all()
        main = self.plans.get(plan_id) or self.plans["main"]
        parts = [
            f"{self.floor}层{self.room}发生{self.type_cn}，严重度 {self.hz['severity']:.2f}、发展速度 "
            f"{self.hz['development_speed']:.2f}，5 分钟等效危险半径 {self.threat_info['radius']:.1f}m，"
            f"直接暴露约 {self.threat_info['exposed_people']:.0f} 人。",
            f"受影响楼层 {'/'.join(map(str, self.win))} 共 {self.people:.0f} 人、"
            f"{len(self.venue.exits())} 个出口；就近出口直线距离约 {self.nearest_exit_m:.0f}m。",
            f"分流后最大出口利用率 {main['max_utilization']:.2f}，"
            f"预计整体疏散 {main['est_total_time_min']:.1f} 分钟。",
            f"综合评分 {self.risk_info['score']:.2f} → {self.risk_info['level']}"
            f"（置信度 {self.risk_info['confidence_pct']:.0f}%）。",
        ]
        prev = memory.last_summary(self.venue.id)
        if prev:
            parts.append(f"历史参照：上次同类处置最大出口利用率 {prev['max_util']:.2f}"
                         f"（{prev['created_at'][:16]}）。")
        return "".join(parts)

    # ---------------- 汇总 ----------------

    def ensure_all(self) -> None:
        """保证五步都算过（LLM 偷懒/少调工具时用来兜底补算）。"""
        for fn in (self.step_perception, self.step_threat, self.step_routes,
                   self.step_flow, self.step_risk):
            fn()

    def base_result(self, event_id: str, created_at: str) -> dict:
        self.ensure_all()
        return {
            "event_id": event_id, "created_at": created_at,
            "input": {"venue_id": self.venue.id, "type": self.hz["type"], "floor": self.floor,
                      "location": {"x": self.hz["x"], "y": self.hz["y"]},
                      "severity": self.hz["severity"], "crowd_scale": self.crowd,
                      "development_speed": self.hz["development_speed"], "floors": self.win,
                      "hazard_room": self.room},
            "threat": {"radius": self.threat_info["radius"],
                       "affected": self.threat_info["affected_nodes"],
                       "exposed": self.threat_info["exposed_people"],
                       "hazard_type": self.threat_info.get("hazard_type"),
                       "profile": self.threat_info.get("profile"),
                       "r0": self.threat_info.get("r0")},
            "plans": {"main": self.plans["main"], "alt1": self.plans["alt1"],
                      "alt2": self.plans["alt2"],
                      "initial_max_utilization": self.plans["initial_max_utilization"]},
            "risk": self.risk_info,
            "realtime": self.realtime_info,
        }