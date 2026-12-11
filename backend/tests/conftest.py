# -*- coding: utf-8 -*-
"""测试环境约定：默认走确定性引擎，不依赖本机 LLM 网关。

原因：ReActAgent 每次事件要 7 次模型调用（本机网关 10–20s），CI/评委机器没有该网关，
测试必须可重复。真实 LLM 链路用 CASSIE_LIVE_LLM=1 单独开启（见 test_react_live.py）。
"""
import os

# 必须在任何 app.* 模块被导入之前设置：settings 会读取 CASSIE_NO_LLM 覆盖 .env
if os.environ.get("CASSIE_LIVE_LLM") == "1":
    os.environ["CASSIE_NO_LLM"] = "false"   # 显式请求真机链路时放行 LLM
else:
    os.environ["CASSIE_NO_LLM"] = "true"
os.environ.setdefault("CASSIE_ENGINE", "auto")