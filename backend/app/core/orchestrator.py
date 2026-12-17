"""事件编排（Day4）：感知 → 威胁 → 路线 → 分流 → 分级 → 人工确认分支 → 广播。

设计说明：
- 编排用后台线程（threading）+ 轮询式 SSE，避免绑定某个请求的事件循环，测试/演示都稳定。
- 每一步写入 Event.steps（SSE 增量推送）与 L0 raw_logs；完成后写 L1/L2/L3。
- LLM 不可用时 broadcast/explain 走规则模板（规格 7.7 降级），不崩溃。
- 高风险分支真实阻塞等待 /confirm（approve / choose_alt / reject），写入 audit。
"""
from __future__ import annotations

import os
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from ..agents import engine as decision_engine
from . import memory
from .pipeline import TYPE_CN, DecisionRun, exit_name, window_of
from .venue import load_venue

TZ = timezone(timedelta(hours=8))
def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, "") or default)
    except (TypeError, ValueError):
        return default


STEP_DELAY = _env_float("CASSIE_STEP_DELAY", 0.18)   # 演示节奏；SSE 可见逐步推进（录屏时可调大到 0.6–0.8）
CONFIRM_TIMEOUT = _env_float("CASSIE_CONFIRM_TIMEOUT", 300.0)  # 高风险等待人工确认的最长秒数

# 兼容旧引用（events.py 历史使用 orchestrator.TYPE_CN / _window）
_window = lambda floor: window_of(floor, 12)  # noqa: E731
_exit_name = lambda venue, exit_id: exit_name(exit_id)  # noqa: E731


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
        self.agent_messages: List[dict] = []
        self.confirm = threading.Event()
        self.confirm_action: Optional[str] = None
        self.confirm_payload: Dict[str, Any] = {}

    def add_step(self, step: dict) -> None:
        with self.lock:
            self.steps.append(step)
        memory.log_raw(self.id, step)

    def snapshot(self) -> dict:
        with self.lock:
            inp = dict(self.payload)
            # 统一输入结构：事件详情同时提供 location{x,y}，避免前端读 input.location 取到空值（起火点错位到 0,0）
            if not isinstance(inp.get("location"), dict) and "x" in inp and "y" in inp:
                inp["location"] = {"x": float(inp["x"]), "y": float(inp["y"])}
            return {"id": self.id, "state": self.state, "created_at": self.created_at,
                    "input": inp, "steps": list(self.steps),
                    "agent_messages": list(self.agent_messages)}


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

_AGENT_TALK = {
    "感知": ("CDM·感知", "DSM·日志", "感知完成：请记录 L0 原始日志并生成 L1 摘要"),
    "评估": ("CDM·评估", "DSM·日志", "威胁评估完成：请写入 L1 并更新 L2"),
    "规划": ("CDM·规划", "DSM·日志", "路线规划完成：请记录可行路径与出口可达性"),
    "分流": ("CDM·分流", "PAS·文案", "分流方案已生成：请准备广播口径与分流说明"),
    "分级": ("CDM·分级", "SMH·状态", "风险评估完成：请按等级切换运行状态"),
    "编排": ("CDM·编排", "SMH·状态", "执行分支已确定：请记录状态迁移与审计"),
    "广播": ("CDM·广播", "PAS·播报", "三通道下发：广播 / 短信 / App 推送"),
    "CDM": ("CDM", "DSM·日志", "写入 L0–L3 并结束本次事件"),
}
_TALK_SEEN: dict = {}


def _emit(ev: Event, step: int, agent: str, action: str, tool: Optional[str],
          thought: str, observation: Any, component: str = "openjiuwen WorkflowAgent") -> None:
    # 步骤号按实际产出顺序自增，避免分支（低风险跳过确认）导致跳号 #7 缺失
    with ev.lock:
        n = len(ev.steps) + 1
    ev.add_step({"step": n, "agent": agent, "action": action, "tool": tool,
                 "thought": thought, "observation": observation, "ts": now_iso(),
                 "component": component})
    role = agent.split("·")[-1] if "·" in agent else agent
    talk = _AGENT_TALK.get(role)
    if talk:
        with ev.lock:
            ev.agent_messages.append({
                "ts": now_iso(), "from": talk[0], "to": talk[1],
                "topic": f"step#{n} {action}", "content": talk[2],
            })
    time.sleep(STEP_DELAY)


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
    run = DecisionRun(p, venue)
    floor, hz, win = run.floor, run.hz, run.win

    def emit(agent: str, action: str, tool: Optional[str], thought: str,
             observation: Any, component: str = "openjiuwen WorkflowAgent") -> None:
        _emit(ev, 0, agent, action, tool, thought, observation, component)

    # 1) 感知 ~ 5) 分级 + 广播草案：交给 openjiuwen 引擎（ReAct → Workflow → 规则 逐级降级）
    info = decision_engine.run_decision(run, emit)
    run.ensure_all()  # 双保险：引擎缺步时补齐算法数据，UI 不出现空值
    engine_info = decision_engine.build_engine_info(info)

    people = run.people
    th = run.threat_info
    plans = run.plans
    main = plans["main"]
    risk = run.risk_info
    nearest_exit = run.nearest_exit_m
    room = run.room
    type_cn = run.type_cn
    crowd = run.crowd

    base = run.base_result(ev.id, ev.created_at)
    base["engine"] = engine_info
    chosen_plan_id = "main"
    # 待确认期间先暴露 threat/plans/risk，前端确认弹窗要用三个方案对比
    with ev.lock:
        ev.result = {**base, "state": ev.state}

    broadcast = run.broadcast_text()
    explain = run.explain_text()

    if risk["level"] == "high":
        _emit(ev, 6, "CDM·编排", "推送待人工确认", "request_confirm",
              "高风险：按规格 5.6 分支，必须由值班人员确认后才下发",
              {"level": risk["level"], "plans": {"main": round(main["max_utilization"], 3),
                                                 "alt1": round(plans["alt1"]["max_utilization"], 3),
                                                 "alt2": round(plans["alt2"]["max_utilization"], 3)}},
              "CASSIE orchestrator（HITL 分支）")
        with ev.lock:
            ev.state = "awaiting_confirm"
        _set_status("emergency")
        ok = ev.confirm.wait(timeout=CONFIRM_TIMEOUT)
        if not ok:
            with ev.lock:
                ev.state = "expired"
            _emit(ev, 7, "CDM·编排", "确认超时", None,
                  f"等待 {int(CONFIRM_TIMEOUT)}s 未获确认，事件终止", {"state": "expired"},
                  "CASSIE orchestrator（HITL 分支）")
            _set_status("standby")
            return
        action = ev.confirm_action or "approve"
        if action == "reject":
            with ev.lock:
                ev.state = "rejected"
            _emit(ev, 7, "CDM·编排", "人工驳回", None, "值班人员驳回本方案，不广播",
                  {"action": action, "operator": ev.confirm_payload.get("operator"),
                   "reason": ev.confirm_payload.get("reason")},
                  "CASSIE orchestrator（HITL 分支）")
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
            broadcast = run.broadcast_text(pid)
            explain = run.explain_text(pid)
            _emit(ev, 7, "CDM·编排", f"采用备选方案 {pid}", "apply_plan",
                  "值班人员选择备选方案，广播按新方案生成",
                  {"plan_id": pid, "max_utilization": round(main["max_utilization"], 3)},
                  "CASSIE orchestrator（HITL 分支）")
        else:
            _emit(ev, 7, "CDM·编排", "人工确认通过", "approve",
                  "值班人员确认下发", {"operator": ev.confirm_payload.get("operator"),
                                       "reason": ev.confirm_payload.get("reason")},
                  "CASSIE orchestrator（HITL 分支）")
    else:
        _emit(ev, 6, "CDM·编排", "低风险自动下发", "auto_dispatch",
              "中/低风险无需人工确认，直接生成广播并下发",
              {"level": risk["level"]}, "CASSIE orchestrator（分支判定）")

    # 7) 广播
    _set_status("recovering")
    _emit(ev, 8, "CDM·广播", "三通道广播下发", "broadcast",
          "按方案主出口与楼层生成中文广播文案，并通过 广播/短信/App 推送 下发",
          {"text": broadcast}, "CASSIE orchestrator（下发）")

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
    """兼容旧签名（历史测试/脚本可能引用）；新代码请用 DecisionRun.broadcast_text。"""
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
    """兼容旧签名；新代码请用 DecisionRun.explain_text。"""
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