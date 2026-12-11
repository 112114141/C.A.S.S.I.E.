"""CASSIE DEMO 后端入口（Day5：单端口托管前端构建产物 + 事件链路）。

启动：uvicorn app.main:app --port 8000
界面：http://127.0.0.1:8000/ ；接口文档 /docs
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.api.routes import router
from app.api.events import router as events_router
from app.api.drills import router as drills_router
from app.agents import engine as decision_engine
from app.core import memory

APP_VERSION = "0.6.0-day6"

_COUNTS = decision_engine.ecosystem_counts()
OPENJIUWEN_AGENTS = _COUNTS["agents"]
OPENJIUWEN_TOOLS = _COUNTS["tools"]

# openjiuwen 可用性探测
try:
    import openjiuwen  # type: ignore
    OPENJIUWEN_VERSION = getattr(openjiuwen, "__version__", "unknown")
    OPENJIUWEN_OK = True
except Exception as exc:  # noqa: BLE001
    OPENJIUWEN_VERSION = f"not-installed ({exc.__class__.__name__})"
    OPENJIUWEN_OK = False

app = FastAPI(title="CASSIE DEMO", version=APP_VERSION,
              description="突发事件智能疏散中央自主决策服务系统 · DEMO")

_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)
app.include_router(events_router)
app.include_router(drills_router)


@app.get("/api/health")
def health():
    eng = decision_engine.engine_status()
    return {
        "status": "ok",
        "version": APP_VERSION,
        "openjiuwen": OPENJIUWEN_VERSION,
        "openjiuwen_ok": OPENJIUWEN_OK,
        "llm_ok": bool(settings.api_key) and not settings.no_llm,
        "no_llm": settings.no_llm,
        "llm_model": settings.model_name if not settings.no_llm else None,
        "engine": {"setting": eng.get("engine_setting"), "last": eng.get("engine"),
                   "mode": eng.get("mode"), "degraded": bool(eng.get("error")) or
                   eng.get("engine") not in (None, "ReActAgent"),
                   "tool_calls": eng.get("tool_calls", 0),
                   "model_calls": eng.get("model_calls", 0),
                   "error": eng.get("error")},
        "agents": OPENJIUWEN_AGENTS,
        "tools": OPENJIUWEN_TOOLS,
        "ui": _DIST_OK,
    }


@app.get("/api/engine")
def engine_info():
    """引擎与生态组件状态（评委/前端都能看到此刻用的是什么引擎）。"""
    return decision_engine.engine_status()


@app.on_event("startup")
def _startup():
    memory.init_db()
    print(f"[CASSIE] version={APP_VERSION} openjiuwen={OPENJIUWEN_VERSION} "
          f"llm={'on' if (settings.api_key and not settings.no_llm) else 'off'} "
          f"engine={settings.engine} agents={OPENJIUWEN_AGENTS} tools={OPENJIUWEN_TOOLS}")


# 前端构建产物（frontend/dist）存在时单端口托管；不存在时 / 回落到接口文档
_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
_DIST_OK = (_DIST / "index.html").exists()

if _DIST_OK:
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="frontend")
else:
    @app.get("/")
    def root():
        return RedirectResponse(url="/docs")