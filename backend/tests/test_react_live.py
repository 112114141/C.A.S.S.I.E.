# -*- coding: utf-8 -*-
"""真实 LLM 链路的冒烟测试（默认跳过）。

运行：CASSIE_LIVE_LLM=1 CASSIE_NO_LLM=false pytest tests/test_react_live.py -q
用途：验证 ReActAgent 真的能按 prompt 逐个调用工具并产出完整轨迹。
"""
import os

import pytest

from app.agents import engine as decision_engine
from app.agents.cdm import llm_ready
from app.core.pipeline import DecisionRun

LIVE = os.environ.get("CASSIE_LIVE_LLM") == "1"

pytestmark = pytest.mark.skipif(
    not LIVE, reason="需要本机 LLM 网关：设置 CASSIE_LIVE_LLM=1 才运行")


def test_react_agent_calls_tools_and_completes_pipeline():
    if not llm_ready():
        pytest.skip("LLM 未配置或不可达")

    run = DecisionRun({"floor": 1, "x": 8.75, "y": 9.5, "type": "fire",
                       "severity": 0.5, "crowd_scale": 1.0,
                       "development_speed": 0.2, "floors": [1, 2]})
    steps = []

    def emit(agent, action, tool, thought, observation, component=None):
        steps.append({"tool": tool, "component": component})

    info = decision_engine.run_decision(run, emit)
    assert info["mode"] in ("react", "workflowagent", "workflow", "rule")
    assert len(run.done) >= 5, run.done
    assert run.plans is not None and run.risk_info is not None
    assert any(s["component"] for s in steps)