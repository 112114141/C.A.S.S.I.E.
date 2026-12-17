# -*- coding: utf-8 -*-
"""模型配置接口（仅本机）：读/写 API Base、Key、模型名、NO_LLM、引擎。"""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from ..agents import cdm
from ..config import ENV_FILE, settings

router = APIRouter()

_ENV_KEYS = {
    "api_base": "API_BASE",
    "api_key": "API_KEY",
    "model_name": "MODEL_NAME",
    "no_llm": "NO_LLM",
    "engine": "ENGINE",
}


class ConfigIn(BaseModel):
    api_base: Optional[str] = None
    api_key: Optional[str] = None
    model_name: Optional[str] = None
    no_llm: Optional[bool] = None
    engine: Optional[str] = None


def _local_only(request: Request) -> None:
    host = (request.client.host if request.client else "") or ""
    if host not in ("127.0.0.1", "::1", "localhost"):
        raise HTTPException(status_code=403, detail="config API is local-only")


@router.get("/api/config")
def get_config(request: Request):
    _local_only(request)
    return {
        "api_base": settings.api_base,
        "model_name": settings.model_name,
        "no_llm": settings.no_llm,
        "engine": settings.engine,
        "api_key_set": bool(settings.api_key),
        "llm_ready": cdm.llm_ready(),
    }


def _write_env(updates: dict) -> None:
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    seen = set()
    out = []
    for ln in lines:
        key = ln.split("=", 1)[0].strip().upper() if "=" in ln and not ln.strip().startswith("#") else None
        if key in updates:
            out.append(f"{key}={updates[key]}")
            seen.add(key)
        else:
            out.append(ln)
    for k, v in updates.items():
        if k not in seen:
            out.append(f"{k}={v}")
    ENV_FILE.write_text("\n".join(out) + "\n", encoding="utf-8")


@router.post("/api/config")
def set_config(body: ConfigIn, request: Request):
    _local_only(request)
    updates: dict = {}
    if body.api_base is not None:
        settings.api_base = body.api_base.strip()
        updates["API_BASE"] = settings.api_base
    if body.api_key is not None:
        settings.api_key = body.api_key.strip()
        updates["API_KEY"] = settings.api_key
    if body.model_name is not None:
        settings.model_name = body.model_name.strip()
        updates["MODEL_NAME"] = settings.model_name
    if body.no_llm is not None:
        settings.no_llm = bool(body.no_llm)
        updates["NO_LLM"] = "true" if settings.no_llm else "false"
    if body.engine is not None:
        eng = body.engine.strip().lower()
        if eng not in ("auto", "react", "workflow", "rule"):
            raise HTTPException(status_code=400, detail="engine must be auto/react/workflow/rule")
        settings.engine = eng
        updates["ENGINE"] = eng
    if updates:
        _write_env(updates)
    return {"ok": True, "llm_ready": cdm.llm_ready(), "saved": list(updates),
            "note": "下一次事件生效（无需重启）"}


__all__ = ["router"]
