"""轨迹采集（Day6）：把 openjiuwen 真实回调转成前端 AgentTrace 的每一步。

为什么用回调而不是自己编步骤：
- AFTER_MODEL_CALL 给出模型这一轮的 assistant 消息（content + tool_calls），
  这是真正的 thought，不是我们事后补的解说；
- AFTER_TOOL_CALL 给出 tool_name / tool_args / tool_result，这是真正的
  action 与 observation。
两条合起来就是 ReAct 的"思考→行动→观察"闭环，前端 component 标
`openjiuwen ReActAgent`，评委能在 openjiuwen 日志里对上同一次调用。
"""
from __future__ import annotations

from typing import Any, Callable, List, Optional

from .tools import tool_meta


def _field(obj: Any, key: str, default: Any = None) -> Any:
    """兼容 dict / dataclass / pydantic 三种 inputs 载体。"""
    if obj is None:
        return default
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _text(value: Any, limit: int = 400) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()[:limit]
    return str(value).strip()[:limit]


class ReActTrace:
    """挂在 ReActAgent 上的轨迹采集器。"""

    def __init__(self, emit: Callable[..., None]) -> None:
        self.emit = emit
        self.thought = ""
        self.answer = ""
        self.tools_called: List[str] = []
        self.model_calls = 0
        self.tool_calls = 0

    # ---- 回调：模型输出（thought / 最终答案）----
    def on_model_call(self, ctx: Any) -> None:
        self.model_calls += 1
        resp = _field(_field(ctx, "inputs"), "response")
        content = _field(resp, "content", "") or ""
        tool_calls = _field(resp, "tool_calls") or []
        content = _text(content, 800)
        if content:
            self.thought = content
        if not tool_calls and content:
            # 没有工具调用 = 本轮是最终回答
            self.answer = content

    # ---- 回调：工具执行（action + observation）----
    def on_tool_call(self, ctx: Any) -> None:
        self.tool_calls += 1
        inputs = _field(ctx, "inputs")
        name = _field(inputs, "tool_name", "") or ""
        args = _field(inputs, "tool_args")
        result = _field(inputs, "tool_result")
        meta = tool_meta(name)
        self.tools_called.append(name)
        thought = self.thought or f"（本轮未输出文字推理，直接调用 {name}）"
        self.emit(meta["agent"], meta["action"], name, thought, result,
                  "openjiuwen ReActAgent")
        self.thought = ""

    # ---- 收尾：把最终答案作为决策汇总步 ----
    def finish(self, output: str) -> None:
        text = _text(output or self.answer, 800)
        if text:
            self.emit("CDM", "AI 决策摘要", None, text,
                      {"engine": "ReActAgent", "tool_calls": self.tool_calls,
                       "model_calls": self.model_calls,
                       "tools": list(dict.fromkeys(self.tools_called))},
                      "openjiuwen ReActAgent")


def summarize_engine(engine: str, trace: Optional[ReActTrace] = None) -> dict:
    if trace is None:
        return {"engine": engine, "tool_calls": 0, "model_calls": 0}
    return {"engine": engine, "tool_calls": trace.tool_calls,
            "model_calls": trace.model_calls,
            "tools": list(dict.fromkeys(trace.tools_called))}