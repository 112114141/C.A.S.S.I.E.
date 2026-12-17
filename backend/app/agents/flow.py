"""主流程编排（Day6）：openjiuwen WorkflowAgent 真跑 Start→…→End。

用途有两条：
1) LLM 不可用 / 超时 / 报错时的降级引擎（规格 7.7），保证事件不崩、数值不减；
2) 演示"同一套算法既能被 ReActAgent 自由编排，也能被固定工作流确定性执行"。

节点与规格 7.3 对齐：
start → perception → threat → routing → flow → grading → branch
      ├─(low)  auto_dispatch ┐
      └─(high) await_confirm ┴→ broadcast → end

注意：真正的"阻塞等人工确认"仍在 orchestrator 的事件线程里做（Workflow 节点不能长期挂起），
branch 节点只负责判定走哪条边，UI 上如实标注。
"""
from __future__ import annotations

import asyncio
import uuid
from typing import Any, Callable, List, Optional, Tuple

from ..core.pipeline import DecisionRun
from .runtime import submit
from .tools import tool_meta

WORKFLOW_ID = "cassie_evac_flow"


def _emit_step(emit: Callable[..., None], tool: str, thought: str, observation: Any) -> None:
    meta = tool_meta(tool)
    emit(meta["agent"], meta["action"], tool, thought, observation,
         "openjiuwen WorkflowAgent")


def build_flow(run: DecisionRun, emit: Callable[..., None],
               flow_id: Optional[str] = None) -> Any:
    """构造工作流图。节点内部直接算算法并把结果 emit 成轨迹。

    flow_id 需要每次唯一：openjiuwen 的全局 resource_mgr 按 id 注册 workflow，
    复同名 id 会命中上一次注册的旧图（旧 run 的闭包），导致轨迹写进已结束的事件。
    """
    from openjiuwen.core.workflow import End, EndConfig, Start, Workflow, WorkflowCard
    from openjiuwen.core.workflow.components.component import WorkflowComponent

    class Stage(WorkflowComponent):
        def __init__(self, tool: str, thought: str, fn: Callable[[], Any],
                     extra: Optional[Callable[[Any], Any]] = None,
                     obs_fn: Optional[Callable[[Any], Any]] = None) -> None:
            super().__init__()
            self.tool = tool
            self.thought = thought
            self.fn = fn
            self.extra = extra
            self.obs_fn = obs_fn

        async def invoke(self, inputs: Any, session: Any, context: Any) -> Any:
            raw = self.fn()
            obs = self.obs_fn(raw) if self.obs_fn is not None else raw
            _emit_step(emit, self.tool, self.thought, obs)
            payload = dict(obs) if isinstance(obs, dict) else {"value": obs}
            if self.extra is not None:
                payload.update(self.extra(raw) or {})
            return payload

    flow = Workflow(card=WorkflowCard(
        id=flow_id or WORKFLOW_ID, name="CASSIE 疏散主流程",
        description="感知→威胁→路线→分流→分级→分支→广播 的确定性编排"))

    flow.set_start_comp("start", Start(), inputs_schema={"query": "${query}"})
    flow.add_workflow_comp("perception", Stage(
        "read_venue", "规则编排节点：读取场所与本层人群", run.step_perception))
    flow.add_workflow_comp("threat", Stage(
        "assess_threat", "规则编排节点：按经验公式计算危险半径与暴露人群", run.step_threat))
    flow.add_workflow_comp("routing", Stage(
        "plan_routes", "规则编排节点：多源 Dijkstra 搜索可用路径", run.step_routes))
    flow.add_workflow_comp("flow", Stage(
        "optimize_flow", "规则编排节点：min-max 出口分流优化", run.step_flow))
    flow.add_workflow_comp("realtime", Stage(
        "simulate_realtime", "规则编排节点：实时人流仿真与拥堵反馈再分配", run.step_realtime))
    flow.add_workflow_comp("grading", Stage(
        "grade_risk", "规则编排节点：按加权规则分级并给出置信度", run.step_risk))
    flow.add_workflow_comp("branch", Stage(
        "branch_decision", "规则编排节点：按风险等级选择自动下发或人工确认",
        run.step_risk,
        lambda obs: {"path": "await_confirm" if obs["level"] == "high" else "auto_dispatch"},
        lambda obs: {"level": obs["level"], "score": obs["score"],
                     "path": "await_confirm" if obs["level"] == "high" else "auto_dispatch"}))
    flow.add_workflow_comp("auto_dispatch", Stage(
        "auto_dispatch", "规则编排节点：中/低风险自动下发", run.step_risk,
        lambda obs: {"dispatch": "auto"},
        lambda obs: {"dispatch": "auto", "level": obs["level"]}))
    flow.add_workflow_comp("await_confirm", Stage(
        "await_confirm", "规则编排节点：高风险置为待人工确认", run.step_risk,
        lambda obs: {"dispatch": "confirm"},
        lambda obs: {"dispatch": "confirm", "level": obs["level"]}))
    flow.add_workflow_comp("broadcast", Stage(
        "draft_broadcast", "规则编排节点：按主方案生成广播与决策解释",
        lambda: {"broadcast": run.broadcast_text(), "explain": run.explain_text()}))
    flow.set_end_comp("end", End(EndConfig(responseTemplate="{{broadcast}}")),
                      inputs_schema={"broadcast": "${broadcast.broadcast}"})

    flow.add_connection("start", "perception")
    flow.add_connection("perception", "threat")
    flow.add_connection("threat", "routing")
    flow.add_connection("routing", "flow")
    flow.add_connection("flow", "realtime")
    flow.add_connection("realtime", "grading")
    flow.add_connection("grading", "branch")

    def router() -> str:
        return "await_confirm" if run.step_risk()["level"] == "high" else "auto_dispatch"

    flow.add_conditional_connection("branch", router)
    flow.add_connection("auto_dispatch", "broadcast")
    flow.add_connection("await_confirm", "broadcast")
    flow.add_connection("broadcast", "end")
    return flow


def _output_text(result: Any) -> str:
    """把 WorkflowOutput / dict 统一成一句可展示的文本。"""
    payload = getattr(result, "result", result)
    if isinstance(payload, dict):
        for key in ("response", "output", "result"):
            if key in payload and payload[key]:
                val = payload[key]
                return val if isinstance(val, str) else str(val)
        return str(payload)
    return str(payload or "")


async def _run_async(run: DecisionRun, emit: Callable[..., None]) -> Tuple[str, str]:
    """在专用事件循环里建图并执行；返回 (mode, 输出)。"""
    from openjiuwen.core.runner.runner import Runner

    # Workflow 对象必须在事件循环线程内构造（其内部会取当前 loop）
    tag = uuid.uuid4().hex[:8]
    flow_id = f"{WORKFLOW_ID}_{tag}"
    agent_id = f"cassie_flow_agent_{tag}"
    flow = build_flow(run, emit, flow_id=flow_id)
    try:
        from openjiuwen.core.application.workflow_agent import (WorkflowAgent,
                                                               WorkflowAgentConfig)
        agent = WorkflowAgent(WorkflowAgentConfig(
            id=agent_id,
            description="CASSIE 疏散主流程编排智能体"))
        agent.add_workflows([flow])
        res = await asyncio.wait_for(Runner.run_agent(agent, {"query": "run"}), 60.0)
        return "WorkflowAgent", _output_text(res)
    except Exception as exc:  # noqa: BLE001  旧版本/配置差异时退回直接跑 workflow
        print(f"[CASSIE] WorkflowAgent 执行失败，回退 Runner.run_workflow："
              f"{type(exc).__name__}: {exc}")
        res = await asyncio.wait_for(Runner.run_workflow(flow, {"query": "run"}), 60.0)
        return "Workflow", _output_text(res)
    finally:
        # 每次事件用唯一 id，跑完即释放，避免全局资源表无限增长
        for fn, rid in ((Runner.resource_mgr.remove_workflow, flow_id),
                        (Runner.resource_mgr.remove_agent, agent_id)):
            try:
                fn(rid)
            except Exception:  # noqa: BLE001
                pass


def run_workflow(run: DecisionRun, emit: Callable[..., None]) -> Tuple[bool, str, str]:
    """同步执行工作流；返回 (是否成功, 模式, 输出/错误)。"""
    try:
        mode, out = submit(_run_async(run, emit), timeout=90.0)
        return True, mode, out
    except Exception as exc:  # noqa: BLE001
        return False, "Workflow", f"{type(exc).__name__}: {exc}"