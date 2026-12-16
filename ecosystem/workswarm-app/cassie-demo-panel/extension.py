"""CASSIE 应急疏散决策台 —— WorkSwarm application plugin (backend)."""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path
from typing import Any

# 本地子包（backend/ 等）先挂 sys.path，否则桌面版报 No module named
sys.path.insert(0, str(Path(__file__).parent))

# 兼容两种宿主 SDK 路径：
# - 2026-12 起的 WorkSwarm：jiuwenswarm.extensions.sdk 是 agent_gateway.extensions.sdk 的转发入口
# - 旧版：jiuwenswarm.extensions.sdk.application_plugin 子模块
try:  # pragma: no cover - 取决于宿主版本
    from jiuwenswarm.extensions.sdk import (
        ApplicationPluginExtension,
        ApplicationPluginServices,
        FrontendContribution,
    )
except ImportError:  # pragma: no cover
    from jiuwenswarm.extensions.sdk.application_plugin import (
        ApplicationPluginExtension,
        ApplicationPluginServices,
        FrontendContribution,
    )

PLUGIN_ID = "cassie-demo-panel"
CONFIG_PATH = Path.home() / ".jiuwenswarm" / (PLUGIN_ID + ".json")

DEFAULTS: dict[str, Any] = {
    "enabled": True,                          # 插件总开关（is_enabled 消费）
    "backend_url": "http://127.0.0.1:8000",   # CASSIE 后端地址（本机 uvicorn 或 docker compose）
}


def _normalize(raw: Any) -> dict[str, Any]:
    """校验并补全配置：未知键丢弃、类型错误回默认值。写盘前必须过这里。"""
    src = raw if isinstance(raw, dict) else {}
    out = dict(DEFAULTS)
    for key, default in DEFAULTS.items():
        val = src.get(key, default)
        if isinstance(default, bool):
            val = val if isinstance(val, bool) else default
        elif isinstance(default, str):
            val = val if isinstance(val, str) else default
        elif isinstance(default, (int, float)):
            val = val if isinstance(val, (int, float)) and not isinstance(val, bool) else default
        out[key] = val
    return out


def _load_config() -> dict[str, Any]:
    try:
        return _normalize(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        return dict(DEFAULTS)


def _save_config(cfg: dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONFIG_PATH.with_suffix(".json.tmp")  # 原子写
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CONFIG_PATH)


class CassieDemoPanelExtension(ApplicationPluginExtension):
    def __init__(self) -> None:
        self.plugin_id = PLUGIN_ID
        self._cfg = _load_config()

    # ── 生命周期 ──────────────────────────────────────────────────
    async def initialize(self, config: Any) -> None:
        # config 是宿主全局配置，不是插件配置。别做重活，会阻塞启动。
        return None

    async def shutdown(self) -> None:
        _save_config(self._cfg)

    def is_enabled(self) -> bool:
        return bool(self._cfg.get("enabled", True))

    # ── 前端 ──────────────────────────────────────────────────────
    def frontend_contributions(self) -> tuple[FrontendContribution, ...]:
        return (
            FrontendContribution(
                id=(PLUGIN_ID + "-page"),
                nav_key=("app:" + PLUGIN_ID),
                title="CASSIE 应急疏散决策台",
                render_mode="iframe",
                entrypoint="index.html",
                position=100,
            ),
        )

    # frontend_asset_root() 基类默认找 <插件目录>/frontend/dist，无需重写。

    # ── WS RPC ────────────────────────────────────────────────────
    def bind_web_channel(self, channel: Any, services: ApplicationPluginServices) -> None:
        del services  # 需要 agent 时: services.require_agent_client()

        async def settings_get(ws, req_id, params, session_id):
            del params, session_id
            await channel.send_response(ws, req_id, ok=True, payload=self._cfg)

        async def settings_update(ws, req_id, params, session_id):
            del session_id
            if not isinstance(params, dict):
                await channel.send_response(
                    ws, req_id, ok=False, error="params must be an object",
                    code="BAD_REQUEST",
                )
                return
            self._cfg = _normalize({**self._cfg, **params})
            _save_config(self._cfg)
            await channel.send_response(ws, req_id, ok=True, payload=self._cfg)

        # 在这里追加业务方法；handler 一律 async (ws, req_id, params, session_id)
        async def backend_status(ws, req_id, params, session_id):
            """探测 CASSIE 后端是否在跑（GET {backend_url}/api/health，3s 超时）。"""
            del params, session_id
            url = str(self._cfg.get("backend_url", "")).rstrip("/") + "/api/health"
            try:
                req = urllib.request.Request(url, headers={"Accept": "application/json"})
                with urllib.request.urlopen(req, timeout=3) as resp:
                    health = json.loads(resp.read().decode("utf-8"))
                await channel.send_response(ws, req_id, ok=True, payload={
                    "running": True, "backend_url": self._cfg.get("backend_url"),
                    "version": health.get("version"), "llm_ok": health.get("llm_ok"),
                    "no_llm": health.get("no_llm"), "engine": health.get("engine"),
                })
            except Exception as exc:  # noqa: BLE001  探测失败=未启动，给出启动指引
                await channel.send_response(ws, req_id, ok=True, payload={
                    "running": False, "backend_url": self._cfg.get("backend_url"),
                    "error": f"{type(exc).__name__}: {exc}",
                })

        channel.register_method(
            "cassie.demo.panel.backend.status", backend_status,
            local_only=True, available_when_disabled=True,
        )
        channel.register_method(
            "cassie.demo.panel.settings.get", settings_get,
            local_only=True, available_when_disabled=True,
        )
        channel.register_method(
            "cassie.demo.panel.settings.update", settings_update,
            local_only=True, available_when_disabled=True,
        )


async def register_extensions(registry: Any) -> list[Any]:
    ext = CassieDemoPanelExtension()
    registry.register_application_plugin(ext)
    return [ext]
