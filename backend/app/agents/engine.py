"""决策引擎门面（Day6）：react → workflow → rule 三级引擎与降级。

为什么要有这一层：
- 事件编排线程只需要说"把 1–5 步算出来并给我轨迹"，不关心背后是 ReActAgent、
  WorkflowAgent 还是纯规则；
- 任何一级失败都不允许污染已产生的轨迹：所有步骤先写进 buffer，成功才 flush；
- 引擎降级事实要能被 /api/health 和 UI 看到（评委需要知道这一步是 AI 还是规则）。
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable, Dict, List, Optional

from ..config import settings
from ..core.pipeline import DecisionRun
from . import cdm
from .flow import run_workflow
from .tools import step_order, tool_meta
from .trace import ReActTrace, summarize_engine

Emit = Callable[..., None]

# rule 引擎的固定轨迹（保证没有 openjiuwen 时 UI 仍完整）
RULE_STEPS: List[Dict[str, str]] = [
    {"tool": "read_venue", "thought": "规则引擎：读取场所与人群数据"},
    {"tool": "assess_threat", "thought": "规则引擎：按 R=R0·(0.5+s)·(1+0.3vt) 计算危险半径"},
    {"tool": "plan_routes", "thought": "规则引擎：多源 Dijkstra 搜索可用路径"},
    {"tool": "optimize_flow", "thought": "规则引擎：min-max 出口分流优化"},
    {"tool": "grade_risk", "thought": "规则引擎：加权评分定级并给出置信度"},
    {"tool": "draft_broadcast", "thought": "规则引擎：按主方案生成广播文案"},
]

_state_lock = threading.Lock()
_last: Dict[str, Any] = {"engine": None, "mode": None, "error": None, "ts": None,
                         "tool_calls": 0, "model_calls": 0}


def _set_last(**kw: Any) -> None:
    with _state_lock:
        _last.update(kw)
        _last["ts"] = time.strftime("%Y-%m-%d %H:%M:%S")


def engine_status() -> Dict[str, Any]:
    with _state_lock:
        return {"engine_setting": settings.engine, "llm_ready": cdm.llm_ready(),
                "openjiuwen_ok": _openjiuwen_ok(), **_last,
                "llm_error": cdm.last_error()}


def _openjiuwen_ok() -> bool:
    try:
        import openjiuwen  # noqa: F401
        return True
    except Exception:  # noqa: BLE001
        return False


def _call(run: DecisionRun, tool: str) -> Any:
    return {
        "read_venue": run.step_perception,
        "assess_threat": run.step_threat,
        "plan_routes": run.step_routes,
        "optimize_flow": run.step_flow,
        "simulate_realtime": run.step_realtime,
        "grade_risk": run.step_risk,
        "draft_broadcast": lambda: {"broadcast": run.broadcast_text(),
                                    "explain": run.explain_text()},
    }[tool]()


def _fill_missing(run: DecisionRun, emit: Emit, called: List[str]) -> int:
    """模型少调工具时补算：轨迹里如实写成 WorkflowAgent 补算，不假装是模型调用的。"""
    done = 0
    for tool in step_order():
        if tool in called:
            continue
        obs = _call(run, tool)
        meta = tool_meta(tool)
        emit(meta["agent"], meta["action"] + "（补算）", tool,
             "模型本轮未调用该工具，由编排层按既定流程补算，保证数值完整",
             obs, "openjiuwen WorkflowAgent")
        done += 1
    return done


def run_decision(run: DecisionRun, emit: Emit) -> Dict[str, Any]:
    """执行 1–5 步（含广播草案），并把成功的轨迹 flush 出去。"""
    buffer: List[tuple] = []

    def buffered(*args: Any, **kwargs: Any) -> None:
        buffer.append((args, kwargs))

    def flush() -> None:
        for args, kwargs in buffer:
            emit(*args, **kwargs)

    setting = (settings.engine or "auto").lower()
    want_react = setting in ("auto", "react")
    info: Dict[str, Any] = {"engine": "rule", "mode": "rule", "filled": 0, "error": None}

    # --- 一级：ReActAgent（真 LLM 编排）---
    if want_react and cdm.llm_ready() and _openjiuwen_ok():
        trace = ReActTrace(buffered)
        ok, out = cdm.run_react(run, trace)
        if ok and trace.tool_calls >= 3:
            trace.finish(out)
            info["filled"] = _fill_missing(run, buffered, trace.tools_called)
            flush()
            info.update(summarize_engine("react", trace))
            info["mode"] = "react"
            _set_last(engine="ReActAgent", mode="react", error=None,
                      tool_calls=trace.tool_calls, model_calls=trace.model_calls)
            return info
        info["error"] = cdm.last_error() or "ReActAgent 工具调用不足，已降级"
        buffer.clear()

    # --- 二级：WorkflowAgent（确定性编排）---
    if _openjiuwen_ok():
        ok, mode, out = run_workflow(run, buffered)
        if ok:
            flush()
            info.update({"engine": "workflow", "mode": mode.lower()})
            _set_last(engine="WorkflowAgent", mode=mode, error=info["error"])
            return info
        info["error"] = f"{info['error'] or ''} | workflow: {out}".strip(" |")
        buffer.clear()

    # --- 三级：纯规则（openjiuwen 不可用）---
    for item in RULE_STEPS:
        meta = tool_meta(item["tool"])
        emit(meta["agent"], meta["action"], item["tool"], item["thought"],
             _call(run, item["tool"]), "rule-fallback")
    info.update({"engine": "rule", "mode": "rule"})
    _set_last(engine="rule-fallback", mode="rule", error=info["error"])
    return info


def ecosystem_counts() -> Dict[str, int]:
    """启动日志与 /api/health 用：当前接入的 openjiuwen Agent 与 ToolCard 数量。"""
    return {"agents": 2, "tools": len(step_order()) + 3}  # ReAct+Workflow；6 算法工具+3 分支骨架


def build_engine_info(info: Dict[str, Any]) -> Dict[str, Any]:
    """/api/health 与事件详情共用的引擎说明。"""
    return {"engine": info.get("engine"), "mode": info.get("mode"),
            "tool_calls": info.get("tool_calls", 0),
            "model_calls": info.get("model_calls", 0),
            "filled_steps": info.get("filled", 0),
            "degraded": bool(info.get("error")) or info.get("engine") != "react",
            "error": info.get("error")}