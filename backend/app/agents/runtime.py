"""异步运行时（Day6）：给 openjiuwen 一个长期存在的事件循环。

为什么不能直接用 asyncio.run：
事件编排跑在 threading 创建的线程里，openjiuwen 的部分接口会在没有当前事件循环时
抛 “There is no current event loop in thread”。这里用一个 daemon 线程持有
run_forever 的循环，所有 Agent/Workflow 调用统一 submit 进去，既避免该问题，
也让多次事件复用同一个循环（省去反复建循环的开销）。
"""
from __future__ import annotations

import asyncio
import threading
from typing import Any, Coroutine, Optional

_lock = threading.Lock()
_loop: Optional[asyncio.AbstractEventLoop] = None
_thread: Optional[threading.Thread] = None


def get_loop() -> asyncio.AbstractEventLoop:
    global _loop, _thread
    with _lock:
        if _loop is None or _loop.is_closed():
            _loop = asyncio.new_event_loop()
            _thread = threading.Thread(target=_loop.run_forever, daemon=True,
                                       name="cassie-ai-loop")
            _thread.start()
        return _loop


def submit(coro: Coroutine[Any, Any, Any], timeout: float = 90.0) -> Any:
    """在专用循环里跑协程并阻塞等结果（超时抛 TimeoutError）。"""
    future = asyncio.run_coroutine_threadsafe(coro, get_loop())
    return future.result(timeout=timeout)


def shutdown() -> None:
    global _loop
    with _lock:
        if _loop is not None and not _loop.is_closed():
            _loop.call_soon_threadsafe(_loop.stop)
        _loop = None