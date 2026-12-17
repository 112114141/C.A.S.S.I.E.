"""CASSIE 后端入口（Day10：单端口托管 + 企业级运维能力）。

启动：uvicorn app.main:app --port 8000
界面：http://127.0.0.1:8000/ ；接口文档 /docs

企业运维能力（详见 docs/operations.md）：
- /api/health     业务健康（版本/引擎/LLM/生态计数）
- /api/healthz    存活探针（liveness，进程活着即 200）
- /api/readyz     就绪探针（readiness，venue 可加载 + DB 可写才 200）
- /metrics        Prometheus 文本指标（请求量/延迟/引擎计数/uptime）
- 可选 API Token 鉴权（CASSIE_API_TOKEN）、请求体大小限制（413）
- 访问日志：单行文本或 JSON（CASSIE_LOG_JSON=true），带 X-Request-ID
"""
from __future__ import annotations

import json
import logging
import time
import uuid
from collections import Counter
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.api.routes import router
from app.api.events import router as events_router
from app.api.drills import router as drills_router
from app.api.config import router as config_router
from app.agents import engine as decision_engine
from app.core import memory
from app.core.venue import load_venue

APP_VERSION = "0.11.0-day11"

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

# ---- 日志与指标 -------------------------------------------------------------
logger = logging.getLogger("cassie.access")
logging.basicConfig(
    level=getattr(logging, str(settings.log_level).upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

_HTTP_COUNTER: Counter = Counter()
_HTTP_LATENCY = {"sum": 0.0, "count": 0}
_START_TS = time.time()

# 免鉴权路径（探针/指标/健康检查）
_AUTH_EXEMPT = ("/api/health", "/api/healthz", "/api/readyz", "/metrics", "/docs", "/openapi.json")


def _auth_exempt(path: str) -> bool:
    return any(path == p or path.startswith(p + "/") for p in _AUTH_EXEMPT)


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


@app.middleware("http")
async def ops_middleware(request: Request, call_next):
    """请求 ID + 可选 Token 鉴权 + 请求体上限 + 访问日志 + HTTP 指标。"""
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    request.state.request_id = rid
    path = request.url.path

    # 请求体大小上限（有 Content-Length 时快速拒绝）
    cl = request.headers.get("content-length")
    if cl and cl.isdigit() and int(cl) > settings.max_body_bytes:
        return JSONResponse(status_code=413,
                            content={"detail": "request body too large", "request_id": rid,
                                     "limit_bytes": settings.max_body_bytes})

    # 可选 API Token（默认关闭；设置 CASSIE_API_TOKEN 后生效）
    if settings.api_token and path.startswith("/api/") and not _auth_exempt(path):
        supplied = request.headers.get("x-api-token", "")
        auth = request.headers.get("authorization", "")
        if auth.lower().startswith("bearer "):
            supplied = supplied or auth[7:].strip()
        if supplied != settings.api_token:
            return JSONResponse(status_code=401,
                                content={"detail": "invalid or missing api token", "request_id": rid})

    t0 = time.perf_counter()
    resp = await call_next(request)
    dt = time.perf_counter() - t0

    route = getattr(request.scope.get("route"), "path", path)
    _HTTP_COUNTER[(request.method, str(resp.status_code), route)] += 1
    _HTTP_LATENCY["sum"] += dt
    _HTTP_LATENCY["count"] += 1
    resp.headers["X-Request-ID"] = rid

    if settings.log_json:
        logger.info(json.dumps({
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "request_id": rid,
            "method": request.method, "path": path, "route": route,
            "status": resp.status_code, "duration_ms": round(dt * 1000, 2),
            "client": request.client.host if request.client else "",
        }, ensure_ascii=False))
    else:
        logger.info("%s %s -> %s %.1fms rid=%s", request.method, path, resp.status_code, dt * 1000, rid)
    return resp


app.include_router(router)
app.include_router(events_router)
app.include_router(drills_router)
app.include_router(config_router)

# 前端构建产物（frontend/dist）存在时单端口托管；不存在时 / 回落到接口文档
_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
_DIST_OK = (_DIST / "index.html").exists()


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
        "ops": {"auth": bool(settings.api_token), "log_json": settings.log_json,
                "max_body_bytes": settings.max_body_bytes, "uptime_s": round(time.time() - _START_TS, 1)},
    }


@app.get("/api/healthz")
def healthz():
    """liveness：进程活着即可（不检查外部依赖），供 Docker/K8s 存活探针。"""
    return {"status": "alive", "uptime_s": round(time.time() - _START_TS, 1)}


@app.get("/api/readyz")
def readyz():
    """readiness：venue 可加载且 SQLite 可读写才 200，否则 503（不应把流量打进来）。"""
    checks: dict = {}
    try:
        venue = load_venue()
        checks["venue"] = bool(venue.floors)
        checks["venue_id"] = venue.id
    except Exception as exc:  # noqa: BLE001
        checks["venue"] = False
        checks["venue_error"] = f"{type(exc).__name__}: {exc}"[:200]
    try:
        conn = memory._conn()
        conn.execute("SELECT 1").fetchone()
        checks["db"] = True
    except Exception as exc:  # noqa: BLE001
        checks["db"] = False
        checks["db_error"] = f"{type(exc).__name__}: {exc}"[:200]
    checks["ui"] = _DIST_OK
    ok = bool(checks.get("venue") and checks.get("db"))
    return JSONResponse(status_code=200 if ok else 503,
                        content={"status": "ready" if ok else "not_ready", **checks})


@app.get("/metrics")
def metrics():
    """Prometheus 文本格式指标（抓取示例见 docs/operations.md）。"""
    eng = decision_engine.engine_status()
    lines = [
        "# HELP cassie_up 1 if the process is up",
        "# TYPE cassie_up gauge",
        "cassie_up 1",
        "# HELP cassie_uptime_seconds process uptime",
        "# TYPE cassie_uptime_seconds gauge",
        f"cassie_uptime_seconds {time.time() - _START_TS:.1f}",
        "# HELP cassie_http_requests_total HTTP requests by method/status/route",
        "# TYPE cassie_http_requests_total counter",
    ]
    for (method, status, route), n in sorted(_HTTP_COUNTER.items()):
        lines.append(
            f'cassie_http_requests_total{{method="{method}",status="{status}",route="{route}"}} {n}')
    lines += [
        "# HELP cassie_http_request_duration_seconds_sum total request time",
        "# TYPE cassie_http_request_duration_seconds_sum counter",
        f"cassie_http_request_duration_seconds_sum {_HTTP_LATENCY['sum']:.3f}",
        "# HELP cassie_http_request_duration_seconds_count request count",
        "# TYPE cassie_http_request_duration_seconds_count counter",
        f"cassie_http_request_duration_seconds_count {_HTTP_LATENCY['count']}",
        "# HELP cassie_engine_tool_calls_last last event tool calls",
        "# TYPE cassie_engine_tool_calls_last gauge",
        f"cassie_engine_tool_calls_last {eng.get('tool_calls', 0)}",
        "# HELP cassie_engine_model_calls_last last event model calls",
        "# TYPE cassie_engine_model_calls_last gauge",
        f"cassie_engine_model_calls_last {eng.get('model_calls', 0)}",
        "# HELP cassie_engine_degraded 1 if the last event used a degraded engine",
        "# TYPE cassie_engine_degraded gauge",
        f"cassie_engine_degraded {1 if (bool(eng.get('error')) or eng.get('engine') not in (None, 'ReActAgent')) else 0}",
        "# HELP cassie_llm_configured 1 if an LLM is configured and enabled",
        "# TYPE cassie_llm_configured gauge",
        f"cassie_llm_configured {1 if (settings.api_key and not settings.no_llm) else 0}",
    ]
    return PlainTextResponse("\n".join(lines) + "\n",
                             media_type="text/plain; version=0.0.4; charset=utf-8")


@app.get("/api/engine")
def engine_info():
    """引擎与生态组件状态（评委/前端都能看到此刻用的是什么引擎）。"""
    return decision_engine.engine_status()


@app.on_event("startup")
def _startup():
    memory.init_db()
    print(f"[CASSIE] version={APP_VERSION} openjiuwen={OPENJIUWEN_VERSION} "
          f"llm={'on' if (settings.api_key and not settings.no_llm) else 'off'} "
          f"engine={settings.engine} agents={OPENJIUWEN_AGENTS} tools={OPENJIUWEN_TOOLS} "
          f"auth={'on' if settings.api_token else 'off'} log_json={settings.log_json}")


if _DIST_OK:
    app.mount("/", StaticFiles(directory=str(_DIST), html=True), name="frontend")
else:
    @app.get("/")
    def root():
        return RedirectResponse(url="/docs")