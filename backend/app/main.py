"""CASSIE DEMO 后端入口（Day1 骨架：FastAPI + CORS + 健康检查 + 场景列表）。"""
import json
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.config import settings

APP_VERSION = "0.1.0-day1"

# openjiuwen 可用性探测（Day1 只探测，不进入核心链路）
try:
    import openjiuwen  # type: ignore
    OPENJIUWEN_VERSION = getattr(openjiuwen, "__version__", "unknown")
    OPENJIUWEN_OK = True
except Exception as exc:  # noqa: BLE001
    OPENJIUWEN_VERSION = f"not-installed ({exc.__class__.__name__})"
    OPENJIUWEN_OK = False

DATA_DIR = Path(__file__).parent / "data"

app = FastAPI(title="CASSIE DEMO", version=APP_VERSION, description="突发事件智能疏散中央自主决策服务系统 · DEMO")

_origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()] or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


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


@app.get("/api/demo/venues")
def venues():
    p = DATA_DIR / "venue_school.json"
    if not p.exists():
        return []
    v = json.loads(p.read_text(encoding="utf-8"))
    return [{
        "id": v.get("id"),
        "name": v.get("name"),
        "floors": len(v.get("floors", [])),
        "levels": [f.get("level") for f in v.get("floors", [])],
    }]


@app.on_event("startup")
def _startup():
    print(f"[CASSIE] version={APP_VERSION} openjiuwen={OPENJIUWEN_VERSION} data_dir={DATA_DIR}")
