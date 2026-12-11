"""CDM 决策智能体（Day6）：openjiuwen ReActAgent 真实接入。

职责边界（重要）：
- 算法数值只来自工具（本地确定性实现），模型负责"决定调用顺序 + 用中文解释结论"；
- 模型若少调工具，engine 会补算并在轨迹里如实标成 WorkflowAgent 步骤，
  不会把没发生过的调用写成发生过。
- 模型不可用、超时、报错都由 engine 捕获并降级，不让事件卡死（规格 7.7）。
"""
from __future__ import annotations

import asyncio
import threading
from typing import Any, Dict, Optional, Tuple

from ..config import settings
from ..core.pipeline import DecisionRun
from .runtime import submit
from .tools import build_tools, tool_call_hint
from .trace import ReActTrace

SYSTEM_PROMPT = (
    "你是 CASSIE-CDM，教学楼突发事件疏散的中央决策模块。"
    "每一步只调用一个工具，并且必须先在回复正文里用一句话说明这一步要做什么、为什么需要它；"
    "调用顺序为：感知 → 威胁评估 → 路线规划 → 分流优化 → 风险分级 → 广播起草。"
    "所有数值只能引用工具返回值，禁止自行估算或改写。"
    "工具全部调用完毕后，用 3 句以内中文给出决策摘要：灾害位置与规模、主方案最大出口利用率与预计疏散时长、"
    "风险等级以及是否需要人工确认。高风险时必须明确写出“需人工确认”。"
)

LLM_TIMEOUT = 90.0
_RUN_LOCK = threading.Lock()
_LAST_ERROR: Optional[str] = None


def llm_ready() -> bool:
    return bool(settings.api_key) and not settings.no_llm


def last_error() -> Optional[str]:
    return _LAST_ERROR


def _set_error(msg: Optional[str]) -> None:
    global _LAST_ERROR
    _LAST_ERROR = msg


def build_agent(run: DecisionRun) -> Tuple[Any, list]:
    """构造 ReActAgent（带本次事件的六个工具）。失败抛异常，由 engine 降级。"""
    from openjiuwen.core.foundation.tool import LocalFunction  # noqa: F401
    from openjiuwen.core.runner.runner import Runner
    from openjiuwen.core.single_agent import AgentCard, ReActAgent, ReActAgentConfig

    tools = build_tools(run)
    for t in tools:
        try:
            # refresh=True：同名工具覆盖为本次事件的闭包（否则会命中上一次事件的旧 run）
            Runner.resource_mgr.add_tool(t, refresh=True)
        except Exception:  # noqa: BLE001  个别版本不支持 refresh 时退回普通注册
            try:
                Runner.resource_mgr.add_tool(t)
            except Exception:  # noqa: BLE001
                pass

    agent = ReActAgent(card=AgentCard(
        id=f"cassie_cdm_{run.floor}", name="CASSIE-CDM",
        description="教学楼突发事件疏散中央决策模块"))
    cfg = (ReActAgentConfig()
           .configure_model_client(provider=settings.model_provider or "openai",
                                   api_key=settings.api_key, api_base=settings.api_base,
                                   model_name=settings.model_name,
                                   verify_ssl=bool(settings.llm_ssl_verify))
           .configure_prompt_template([{"role": "system", "content": SYSTEM_PROMPT}])
           .configure_max_iterations(8)
           .configure_parallel_tool_calls(False))
    agent.configure(cfg)
    for t in tools:
        agent.ability_manager.add(t.card)
    return agent, tools


async def _run_async(run: DecisionRun, trace: ReActTrace) -> str:
    from openjiuwen.core.runner.runner import Runner
    from openjiuwen.core.single_agent.rail.base import AgentCallbackEvent

    agent, _tools = build_agent(run)
    await agent.register_callback(AgentCallbackEvent.AFTER_MODEL_CALL, trace.on_model_call)
    await agent.register_callback(AgentCallbackEvent.AFTER_TOOL_CALL, trace.on_tool_call)
    result = await Runner.run_agent(agent, {"query": tool_call_hint(run)})
    if isinstance(result, dict):
        return str(result.get("output") or "")
    return str(result or "")


def run_react(run: DecisionRun, trace: ReActTrace) -> Tuple[bool, str]:
    """同步执行一次 ReActAgent；返回 (是否成功, 模型输出/错误说明)。"""
    with _RUN_LOCK:  # Runner 全局资源，串行化避免并发事件互相污染
        try:
            output = submit(_run_async(run, trace), timeout=LLM_TIMEOUT)
            _set_error(None)
            return True, output
        except Exception as exc:  # noqa: BLE001
            _set_error(f"{type(exc).__name__}: {exc}")
            return False, str(exc)