# -*- coding: utf-8 -*-
"""官方 HITL Rail 接入验证（C 层）。

目的：证明 openJiuwen 官方的人机确认 Rail（ConfirmInterruptRail）能在本项目的
core ReActAgent 上注册，并按「请求中断 / 批准 / 拒绝」三种决策工作——把答辩里
「映射官方 HITL」从文档层面落到可运行的代码证据上。

边界（与 docs/decisions.md §1 微调2 一致，如实标注）：
- 运行时主链路的高风险确认仍用自研 ConfirmDialog：官方 ConfirmPayload 只有
  approved / feedback，表达不了我们弹窗里的「主方案 / 备选1 / 备选2」多方案选择；
- 本测试只验证「若要把敏感工具（如 auto_dispatch 广播下发）接到官方 Rail，机制是通的」，
  不改变现有事件链路与已验收的演示数值。

依赖说明：openjiuwen 的 harness.rails 会拉入 opentelemetry.exporter；本项目主链路
只依赖 openjiuwen.core，因此这里做可选依赖保护——缺失时 skip，不影响其余测试。
"""
import asyncio

import pytest

try:
    from openjiuwen.harness.rails.interrupt.confirm_rail import ConfirmInterruptRail
    from openjiuwen.harness.rails.interrupt.interrupt_base import (
        ApproveResult,
        InterruptResult,
        RejectResult,
    )
    from openjiuwen.core.foundation.llm.schema.tool_call import ToolCall
    from openjiuwen.core.single_agent import AgentCard, ReActAgent

    _RAIL_OK = True
    _RAIL_ERR = ""
except Exception as exc:  # noqa: BLE001  harness 层可选依赖缺失
    _RAIL_OK = False
    _RAIL_ERR = f"{type(exc).__name__}: {exc}"

pytestmark = pytest.mark.skipif(not _RAIL_OK, reason=f"openjiuwen harness.rails 不可用: {_RAIL_ERR}")


def _tool_call(name: str = "auto_dispatch") -> "ToolCall":
    return ToolCall(id="call_1", type="function", name=name, arguments="{}")


def test_confirm_rail_interrupt_approve_reject():
    """首次无输入 → 中断请求；批准 → ApproveResult；拒绝 → RejectResult。"""
    rail = ConfirmInterruptRail(tool_names=["auto_dispatch"])

    async def scenario():
        r1 = await rail.resolve_interrupt(None, _tool_call(), None)
        assert isinstance(r1, InterruptResult), type(r1)
        assert r1.request.auto_confirm_key == "auto_dispatch"

        r2 = await rail.resolve_interrupt(None, _tool_call(), {"approved": True})
        assert isinstance(r2, ApproveResult), type(r2)

        r3 = await rail.resolve_interrupt(
            None, _tool_call(), {"approved": False, "feedback": "高风险驳回"})
        assert isinstance(r3, RejectResult), type(r3)

    asyncio.run(scenario())


def test_confirm_rail_only_watches_registered_tools():
    """只有注册进 tool_names 的工具才会被拦截。"""
    rail = ConfirmInterruptRail(tool_names=["auto_dispatch"])
    assert rail.get_tools() == {"auto_dispatch"}
    rail.add_tool("dispatch_broadcast")
    assert "dispatch_broadcast" in rail.get_tools()


def test_confirm_rail_registers_on_core_react_agent():
    """关键证据：官方 Rail 能挂到本项目的 core ReActAgent 上（register_rail 不报错）。"""
    async def scenario():
        agent = ReActAgent(card=AgentCard(
            id="rail_probe", name="rail_probe", description="HITL rail capability probe"))
        rail = ConfirmInterruptRail(tool_names=["auto_dispatch"])
        await agent.register_rail(rail)
        assert "auto_dispatch" in rail.get_tools()

    asyncio.run(scenario())
