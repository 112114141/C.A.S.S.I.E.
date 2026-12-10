"""CASSIE DEMO 后端入口（Day3：1–4 层精建场景 + 受影响楼层分流）。"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.config import settings
from app.api.routes import router
from app.api.events import router as events_router
from app.core import memory

APP_VERSION = "0.4.0-day4"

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


@app.get("/")
def root():
    return RedirectResponse(url="/docs")


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "version": APP_VERSION,
        "openjiuwen": OPENJIUWEN_VERSION,
        "openjiuwen_ok": OPENJIUWEN_OK,
        "llm_ok": bool(settings.api_key) and not settings.no_llm,
        "no_llm": settings.no_llm,
    }


@app.on_event("startup")
def _startup():
    memory.init_db()
    print(f"[CASSIE] version={APP_VERSION} openjiuwen={OPENJIUWEN_VERSION}")
