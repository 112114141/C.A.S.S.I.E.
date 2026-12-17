"""CASSIE 工具层（Day6）：把五步算法注册成 openjiuwen ToolCard/LocalFunction。

设计要点：
- 工具函数是真实算法调用（core/pipeline.DecisionRun），不做任何 LLM 生成，
  所以同一输入无论走 ReActAgent 还是 WorkflowAgent，数值完全一致，可复算。
- 参数全部可选，默认取事件上下文；避免模型传参把 severity/坐标改漂。
- 每个工具返回精简结构化结果，既是 observation 也是降级时的兜底数据。
"""
from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

from openjiuwen.core.foundation.tool import LocalFunction, ToolCard

from ..core.pipeline import DecisionRun

# 工具 id → (中文动作名, Agent 展示名, 说明)
TOOL_META: Dict[str, Dict[str, str]] = {
    "read_venue": {"agent": "CDM·感知", "action": "读取场所与人群"},
    "assess_threat": {"agent": "CDM·评估", "action": "计算威胁半径与暴露人群"},
    "plan_routes": {"agent": "CDM·规划", "action": "多源 Dijkstra 搜索可用路径"},
    "optimize_flow": {"agent": "CDM·规划", "action": "min-max 出口分流优化"},
    "simulate_realtime": {"agent": "CDM·分流", "action": "实时人流仿真与拥堵反馈再分配"},
    "grade_risk": {"agent": "CDM·分级", "action": "规则分级与置信度"},
    "draft_broadcast": {"agent": "CDM·广播", "action": "生成广播与决策解释"},
    # 工作流分支骨架（不对模型暴露，仅供 WorkflowAgent 轨迹标注）
    "branch_decision": {"agent": "CDM·编排", "action": "分支判定：自动下发 / 待人工确认"},
    "auto_dispatch": {"agent": "CDM·编排", "action": "低风险自动下发"},
    "await_confirm": {"agent": "CDM·编排", "action": "高风险置为待人工确认"},
}

_STEP_ORDER = ["read_venue", "assess_threat", "plan_routes", "optimize_flow",
               "simulate_realtime", "grade_risk", "draft_broadcast"]


def _obj(props: Dict[str, Any], required: Optional[List[str]] = None) -> dict:
    return {"type": "object", "properties": props, "required": required or []}


def build_tools(run: DecisionRun) -> List[LocalFunction]:
    """针对一次事件构造六个工具（闭包持有本次运行的 DecisionRun）。"""

    def read_venue(floor: Optional[int] = None) -> dict:
        return run.step_perception()

    def assess_threat(severity: Optional[float] = None,
                      development_speed: Optional[float] = None) -> dict:
        # 允许模型显式传参，但仅在事件未给该字段时才生效，保证与 UI 输入一致
        return run.step_threat()

    def plan_routes(crowd_scale: Optional[float] = None) -> dict:
        return run.step_routes()

    def optimize_flow() -> dict:
        return run.step_flow()

    def simulate_realtime(step_s: Optional[int] = None) -> dict:
        return run.step_realtime()

    def grade_risk() -> dict:
        return run.step_risk()

    def draft_broadcast() -> dict:
        return {"broadcast": run.broadcast_text(), "explain": run.explain_text()}

    specs = [
        ("read_venue", "读取场所与本层人群",
         "读取场所名、受影响楼层、区域数、在楼人数与全部安全出口容量。必须第一步调用。",
         _obj({"floor": {"type": "integer", "description": "楼层号，可省略"}}), read_venue),
        ("assess_threat", "计算威胁半径与暴露人群",
         "按 R=R0·(0.5+s)·(1+0.3vt) 计算危险半径、受影响节点数与暴露人数。第二步调用。",
         _obj({"severity": {"type": "number", "description": "严重度 0~1，可省略"},
               "development_speed": {"type": "number", "description": "发展速度 0~1，可省略"}}), assess_threat),
        ("plan_routes", "规划每区域到出口的疏散路线",
         "全楼层统一图搜索多源 Dijkstra，危险区按代价惩罚或封边。第三步调用。",
         _obj({"crowd_scale": {"type": "number", "description": "人流放大系数，可省略"}}), plan_routes),
        ("optimize_flow", "优化出口分流方案",
         "以最小化最大出口利用率为目标迭代转移人群，产出主方案与两个备选。第四步调用。",
         _obj({}), optimize_flow),
        ("simulate_realtime", "实时人流分流仿真",
         "按 30s 推进人流：区域按剩余/ETA 释放（门限 40 人/分），出口容量限流排队，利用率>0.9 时动态再分配给最空出口；返回逐帧与再分配事件。第五步调用。",
         _obj({"step_s": {"type": "integer", "description": "步长秒，可省略（默认30）"}}), simulate_realtime),
        ("grade_risk", "风险分级与置信度",
         "按灾种权重评分（fire 0.4/0.3；gas/chem/explosion 调整严重度与出口阈值；panic 密度权重更高）并给置信度。第六步调用。",
         _obj({}), grade_risk),
        ("draft_broadcast", "生成广播文案与决策解释",
         "依据主方案主出口与楼层生成中文广播文案和决策解释。最后一步调用。",
         _obj({}), draft_broadcast),
    ]

    tools: List[LocalFunction] = []
    for tid, cn_name, desc, params, fn in specs:
        # 工具 name 必须是 ASCII（OpenAI 兼容网关对 function name 有字符集限制），
        # 中文名放进 description，模型靠 description 理解工具用途。
        tools.append(LocalFunction(
            card=ToolCard(id=tid, name=tid, description=f"{cn_name}：{desc}",
                          input_params=params),
            func=fn,
        ))
    return tools


def tool_meta(tool_name: str) -> dict:
    return TOOL_META.get(tool_name, {"agent": "CDM", "action": tool_name})


def step_order() -> List[str]:
    return list(_STEP_ORDER)


def tool_call_hint(run: DecisionRun) -> str:
    """给模型的任务描述（纯文本，不是 prompt template）。"""
    return (
        f"教学楼{run.floor}层「{run.room}」发生{run.type_cn}，严重度 {run.hz['severity']:.2f}，"
        f"发展速度 {run.hz['development_speed']:.2f}，行人流放大系数 {run.crowd:.2f}，"
        f"受影响楼层 {run.win}。请依次调用工具完成感知、威胁评估、路线规划、分流优化、"
        f"风险分级与广播起草；工具返回数值必须原样引用，不得自行估算。"
    )


def build_tool_registrar(run: DecisionRun) -> Callable[[], List[LocalFunction]]:
    """返回一个工厂，方便 engine 在 asyncio 上下文里注册工具。"""
    return lambda: build_tools(run)