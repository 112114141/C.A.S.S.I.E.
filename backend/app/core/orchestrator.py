"""事件编排（Day4）：感知 → 威胁 → 路线 → 分流 → 分级 → 人工确认分支 → 广播。

设计说明：
- 编排用后台线程（threading）+ 轮询式 SSE，避免绑定某个请求的事件循环，测试/演示都稳定。
- 每一步写入 Event.steps（SSE 增量推送）与 L0 raw_logs；完成后写 L1/L2/L3。
- LLM 不可用时 broadcast/explain 走规则模板（规格 7.7 降级），不崩溃。
- 高风险分支真实阻塞等待 /confirm（approve / choose_alt / reject），写入 audit。
"""
from __future__ import annotations

import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from . import memory
from .graph import compute_routes
from .risk_rules import evaluate_risk
from .split_flow import build_plans
from .threat_model import compute_threat
from .venue import load_venue

TZ = timezone(timedelta(hours=8))
STEP_DELAY = 0.18          # 演示节奏；SSE 可见逐步推进
CONFIRM_TIMEOUT = 300.0    # 高风险等待人工确认的最长秒数

TYPE_CN = {"fire": "火灾", "panic": "拥挤踩踏风险", "gas": "有毒气体泄漏",
           "explosion": "爆炸", "chemical": "化学品泄漏"}


def now_iso() -> str:
    return datetime.now(TZ).isoformat(timespec="seconds")


class Event:
    def __init__(self, payload: dict):
        self.id = "evt_" + uuid.uuid4().hex[:10]
        self.payload = payload
        self.state = "running"
        self.created_at = now_iso()
        self.steps: List[dict] = []
        self.result: Dict[str, Any] = {}
        self.lock = threading.Lock()
        self.confirm = threading.Event()
        self.confirm_action: Optional[str] = None
        self.confirm_payload: Dict[str, Any] = {}

    def add_step(self, step: dict) -> None:
        with self.lock:
            self.steps.append(step)
        memory.log_raw(self.id, step)

    def snapshot(self) -> dict:
        with self.lock:
            return {"id": self.id, "state": self.state, "created_at": self.created_at,
                    "input": self.payload, "steps": list(self.steps)}


EVENTS: Dict[str, Event] = {}
_events_lock = threading.Lock()
_status_lock = threading.Lock()
_smh = {"state": "standby", "since": now_iso()}


def get_status() -> dict:
    with _status_lock:
        return dict(_smh)


def _set_status(state: str) -> None:
    with _status_lock:
        if _smh["state"] != state:
            _smh["state"] = state
            _smh["since"] = now_iso()


def list_events(limit: int = 20) -> List[dict]:
    with _events_lock:
        items = sorted(EVENTS.values(), key=lambda e: e.created_at, reverse=True)[:limit]
    return [{"id": e.id, "state": e.state, "created_at": e.created_at,
             "type": e.payload.get("type"), "floor": e.payload.get("floor")} for e in items]


def create_event(payload: dict) -> Event:
    ev = Event(payload)
    with _events_lock:
        EVENTS[ev.id] = ev
    _set_status("awake")
    t = threading.Thread(target=_run, args=(ev,), daemon=True)
    t.start()
    return ev


def get_event(event_id: str) -> Optional[Event]:
    return EVENTS.get(event_id)


# ---------------- 编排主体 ----------------

def _emit(ev: Event, step: int, agent: str, action: str, tool: Optional[str],
          thought: str, observation: Any, component: str = "openjiuwen WorkflowAgent") -> None:
    # 步骤号按实际产出顺序自增，避免分支（低风险跳过确认）导致跳号 #7 缺失
    with ev.lock:
        n = len(ev.steps) + 1
    ev.add_step({"step": n, "agent": agent, "action": action, "tool": tool,
                 "thought": thought, "observation": observation, "ts": now_iso(),
                 "component": component})
    time.sleep(STEP_DELAY)


def _window(floor: int) -> List[int]:
    return [f for f in (floor - 1, floor, floor + 1) if 1 <= f <= 12]


def _nearest_room_name(venue, floor: int, x: float, y: float) -> str:
    best, best_d = f"{floor}层", float("inf")
    for a in venue.areas:
        if a.floor != floor:
            continue
        d = ((a.anchor[0] - x) ** 2 + (a.anchor[1] - y) ** 2) ** 0.5
        if d < best_d:
            best_d, best = d, a.name
    return best


def _exit_name(venue, exit_id: str) -> str:
    n = venue.nodes.get(exit_id)
    return {"exit_north": "北门", "exit_main_south": "大厅正门",
            "exit_east": "东门", "exit_south": "南门"}.get(exit_id, exit_id)


def _run(ev: Event) -> None:
    try:
        _pipeline(ev)
    except Exception as exc:  # noqa: BLE001
        with ev.lock:
            ev.state = "error"
        _emit(ev, len(ev.steps) + 1, "CDM", "error", None, "编排异常", {"error": str(exc)})
        _set_status("standby")


def _pipeline(ev: Event) -> None:
    p = ev.payload
    venue = load_venue()
    floor = int(p.get("floor", 1))
    hz = {"floor": floor, "x": float(p["x"]), "y": float(p["y"]),
          "type": p.get("type", "fire"), "severity": float(p.get("severity", 0.5)),
          "development_speed": float(p.get("development_speed", 0.2))}
    crowd = float(p.get("crowd_scale", 1.0))
    win = p.get("floors") or _window(floor)
    win = [int(f) for f in win if 1 <= int(f) <= 12] or [floor]
    room = _nearest_room_name(venue, floor, hz["x"], hz["y"])
    type_cn = TYPE_CN.get(hz["type"], hz["type"])

    # 1) 感知
    floors = [f for f in venue.floors if f["level"] in win]
    people = sum(a["people"] for f in floors for a in f["areas"])
    exits = [{"id": e.id, "capacity_per_min": e.capacity_per_min} for e in venue.exits()]
    _emit(ev, 1, "CDM·感知", "读取场所与人群", "read_venue",
          f"读取 {venue.name} 受影响楼层 {win} 的区域/出口/人流数据",
          {"venue": venue.name, "floors": win, "areas": sum(len(f["areas"]) for f in floors),
           "people": people, "exits": exits, "hazard_room": room},
          "openjiuwen ReActAgent")

    # 2) 威胁评估
    th = compute_threat(hz, venue)
    _emit(ev, 2, "CDM·评估", "计算威胁半径与暴露人群", "assess_threat",
          f"按 R=R0·(0.5+s)·(1+0.3vt) 计算，s={hz['severity']}, v={hz['development_speed']}",
          {"radius_m": round(th["radius"], 2), "affected_nodes": len(th["affected_nodes"]),
           "exposed_people": round(th["exposed_people"], 1)},
          "openjiuwen ReActAgent")

    # 3) 路线规划
    routes = compute_routes(venue, hz, crowd, win)
    no_route = [aid for aid, r in routes.items() if not r["routes"]]
    sample = []
    for aid, r in list(routes.items()):
        if r["routes"]:
            best = r["routes"][0]
            sample.append({"area": r["area_id"], "floor": r["floor"],
                           "exit": best["exit_id"], "time_min": round(best["time_min"], 2)})
    sample.sort(key=lambda s: -s["time_min"])
    _emit(ev, 3, "CDM·规划", "多源 Dijkstra 搜索可用路径", "plan_routes",
          "全楼层统一图搜索，危险区按 edge_cost 惩罚/封边",
          {"areas": len(routes), "routed": len(routes) - len(no_route),
           "blocked_areas": no_route, "slowest": sample[:3]},
          "openjiuwen ReActAgent")

    # 4) 分流
    plans = build_plans(venue, hz, crowd, win)
    main = plans["main"]
    _emit(ev, 4, "CDM·规划", "min-max 出口分流优化", "optimize_flow",
          "目标最小化 max(出口利用率)，迭代转移 ≤10 轮",
          {"initial_max_utilization": round(plans["initial_max_utilization"], 3),
           "main_max_utilization": round(main["max_utilization"], 3),
           "alt1": round(plans["alt1"]["max_utilization"], 3),
           "alt2": round(plans["alt2"]["max_utilization"], 3),
           "est_total_time_min": round(main["est_total_time_min"], 2),
           "exit_utilization": {k: round(v, 3) for k, v in main["exit_utilization"].items()}},
          "openjiuwen WorkflowAgent")

    # 5) 风险分级
    # 最近“安全出口”：本层有 exit 节点（1F 的门）就按门算；上层无 exit（Word：各层安全出口=中间+两边楼梯）
    # 则按本层楼梯口算。避免把 1F 楼梯也计入导致“任何位置都<15m”而无法出现低风险。
    egress = [n for n in venue.nodes.values() if n.floor == floor and n.type == "exit"]
    if not egress:
        egress = [n for n in venue.nodes.values() if n.floor == floor and n.type == "stair"]
    nearest_exit = min((((n.x - hz["x"]) ** 2 + (n.y - hz["y"]) ** 2) ** 0.5)
                       for n in egress) if egress else 30.0
    density = people / (len(floors) * 2125.0) if floors else 0.0
    exposed_ratio = min(1.0, th["exposed_people"] / max(1.0, people))
    risk = evaluate_risk(hz["severity"], min(1.0, density / 1.0), exposed_ratio,
                         min(1.0, nearest_exit / 50.0),
                         crowd_density=density, nearest_exit_dist_m=nearest_exit)
    _emit(ev, 5, "CDM·分级", "规则分级与置信度", "grade_risk",
          "score=0.4·severity+0.3·密度+0.2·暴露比+0.1·(1-距出口)",
          {"level": risk["level"], "score": round(risk["score"], 3),
           "confidence_pct": risk["confidence_pct"], "rules": risk["triggered_rules"],
           "crowd_density": round(density, 2), "nearest_exit_m": round(nearest_exit, 1)},
          "openjiuwen ReActAgent")

    base = {
        "event_id": ev.id, "created_at": ev.created_at,
        "input": {"venue_id": venue.id, "type": hz["type"], "floor": floor,
                  "location": {"x": hz["x"], "y": hz["y"]},
                  "severity": hz["severity"], "crowd_scale": crowd,
                  "development_speed": hz["development_speed"], "floors": win,
                  "hazard_room": room},
        "threat": {"radius": round(th["radius"], 2),
                   "affected": len(th["affected_nodes"]),
                   "exposed": round(th["exposed_people"], 1)},
        "plans": {"main": main, "alt1": plans["alt1"], "alt2": plans["alt2"],
                  "initial_max_utilization": plans["initial_max_utilization"]},
        "risk": {"level": risk["level"], "score": round(risk["score"], 3),
                 "confidence": risk["confidence"],
                 "confidence_pct": risk["confidence_pct"],
                 "nearest_exit_m": round(nearest_exit, 1),
                 "rules": risk["triggered_rules"]},
    }
    chosen_plan_id = "main"
    # 待确认期间先暴露 threat/plans/risk，前端确认弹窗要用三个方案对比
    with ev.lock:
        ev.result = {**base, "state": ev.state}

    broadcast = _broadcast_text(venue, hz, type_cn, room, win, main, risk, th["radius"])
    explain = _explain(venue, hz, type_cn, room, win, people, th, main, risk, nearest_exit)

    if risk["level"] == "high":
        _emit(ev, 6, "CDM·编排", "推送待人工确认", "request_confirm",
              "高风险：按规格 5.6 分支，必须由值班人员确认后才下发",
              {"level": risk["level"], "plans": {"main": round(main["max_utilization"], 3),
                                                 "alt1": round(plans["alt1"]["max_utilization"], 3),
                                                 "alt2": round(plans["alt2"]["max_utilization"], 3)}},
              "openjiuwen WorkflowAgent")
        with ev.lock:
            ev.state = "awaiting_confirm"
        _set_status("emergency")
        ok = ev.confirm.wait(timeout=CONFIRM_TIMEOUT)
        if not ok:
            with ev.lock:
                ev.state = "expired"
            _emit(ev, 7, "CDM·编排", "确认超时", None,
                  f"等待 {int(CONFIRM_TIMEOUT)}s 未获确认，事件终止", {"state": "expired"})
            _set_status("standby")
            return
        action = ev.confirm_action or "approve"
        if action == "reject":
            with ev.lock:
                ev.state = "rejected"
            _emit(ev, 7, "CDM·编排", "人工驳回", None, "值班人员驳回本方案，不广播",
                  {"action": action, "operator": ev.confirm_payload.get("operator"),
                   "reason": ev.confirm_payload.get("reason")})
            _set_status("standby")
            return
        # approve / choose_alt 都尊重所选方案：选 alt1/alt2 时按该方案重算广播
        pid = ev.confirm_payload.get("plan_id") or "main"
        if action == "choose_alt" and pid == "main":
            pid = "alt2"
        if pid in ("alt1", "alt2") and pid in plans:
            main = plans[pid]
            chosen_plan_id = pid
            base["plans"]["main"] = main
            broadcast = _broadcast_text(venue, hz, type_cn, room, win, main, risk, th["radius"])
            _emit(ev, 7, "CDM·编排", f"采用备选方案 {pid}", "apply_plan",
                  "值班人员选择备选方案，广播按新方案生成",
                  {"plan_id": pid, "max_utilization": round(main["max_utilization"], 3)})
        else:
            _emit(ev, 7, "CDM·编排", "人工确认通过", "approve",
                  "值班人员确认下发", {"operator": ev.confirm_payload.get("operator"),
                                       "reason": ev.confirm_payload.get("reason")})
    else:
        _emit(ev, 6, "CDM·编排", "低风险自动下发", "auto_dispatch",
              "中/低风险无需人工确认，直接生成广播并下发",
              {"level": risk["level"]})

    # 7) 广播
    _set_status("recovering")
    _emit(ev, 8, "CDM·广播", "生成广播文案并下发", "broadcast",
          "按方案主出口与楼层生成中文广播文案（LLM 不可用时规则模板）",
          {"text": broadcast}, "openjiuwen WorkflowAgent")

    result = {**base, "state": "dispatched",
              "broadcast": {"text": broadcast, "channels": ["广播", "短信", "App 推送"],
                            "ts": now_iso()},
              "decision": {"explain": explain, "plan_id": chosen_plan_id},
              "audit": memory.list_audit(ev.id)}
    # 先落库再置终态：保证前端看到 dispatched 时，/api/history 已可检索（历史参照不丢失）
    congested = max(main["exit_utilization"], key=lambda k: main["exit_utilization"][k]) \
        if main["exit_utilization"] else None
    memory.save_summary(ev.id, {
        "venue_id": venue.id, "type": hz["type"], "floor": floor, "severity": hz["severity"],
        "risk_level": risk["level"], "people": people,
        "max_util": main["max_utilization"], "est_time": main["est_total_time_min"],
        "created_at": now_iso()})
    memory.save_decision(ev.id, "main", result, now_iso())
    memory.update_profile(venue.id, people, main["max_utilization"],
                          main["est_total_time_min"], congested, now_iso())
    with ev.lock:
        ev.state = "dispatched"
        ev.result = result

    _emit(ev, 9, "CDM", "写入记忆并结束", "save_memory",
          "L0 轨迹、L1 摘要、L2 决策、L3 场所画像已落库",
          {"layers": ["L0 raw_logs", "L1 event_summaries", "L2 structured_decisions",
                      "L3 venue_profiles"]})
    _set_status("standby")


def _broadcast_text(venue, hz, type_cn, room, win, main, risk, radius: float) -> str:
    exits_used = []
    for r in main.get("routes", []):
        nm = _exit_name(venue, r["exit_id"])
        if nm not in exits_used:
            exits_used.append(nm)
    floors_cn = "、".join(f"{f}层" for f in win)
    exit_txt = "、".join(exits_used) if exits_used else "就近安全出口"
    return (f"【CASSIE 应急广播】{venue.name}{hz['floor']}层{room}发生{type_cn}，"
            f"危险半径约 {radius:.0f}m。"
            f"{floors_cn}人员请立即沿疏散指示从{exit_txt}有序撤离："
            f"弯腰低姿、湿毛巾捂口鼻，禁止乘坐电梯、禁止返回取物；"
            f"其余楼层保持原地、关闭防火门，等待进一步指令。"
            f"（风险等级：{risk['level']}，预计疏散 {main.get('est_total_time_min', 0):.1f} 分钟）")


def _explain(venue, hz, type_cn, room, win, people, th, main, risk,
             nearest_exit_m: float = 0.0) -> str:
    parts = [
        f"{hz['floor']}层{room}发生{type_cn}，严重度 {hz['severity']:.2f}、发展速度 "
        f"{hz['development_speed']:.2f}，5 分钟等效危险半径 {th['radius']:.1f}m，"
        f"直接暴露约 {th['exposed_people']:.0f} 人。",
        f"受影响楼层 {'/'.join(map(str, win))} 共 {people:.0f} 人、{len(venue.exits())} 个出口；"
        f"就近出口直线距离约 {nearest_exit_m:.0f}m。",
        f"分流后最大出口利用率 {main['max_utilization']:.2f}，"
        f"预计整体疏散 {main['est_total_time_min']:.1f} 分钟。",
        f"综合评分 {risk['score']:.2f} → {risk['level']}（置信度 {risk['confidence_pct']:.0f}%）。",
    ]
    prev = memory.last_summary(venue.id)
    if prev:
        parts.append(f"历史参照：上次同类处置最大出口利用率 {prev['max_util']:.2f}"
                     f"（{prev['created_at'][:16]}）。")
    return "".join(parts)