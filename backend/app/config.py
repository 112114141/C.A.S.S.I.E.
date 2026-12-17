"""CASSIE 配置。

优先级：`CASSIE_*` 环境变量 > `backend/.env` > 代码默认值。

为什么不直接用 pydantic 的无前缀 env：本机/评委机器上常存在 MODEL_NAME、API_BASE
这类通用变量（例如本机就设了 MODEL_NAME=openpangu-2.0-pro），无前缀读取会被静默覆盖，
把请求打到错误网关。因此这里只从项目 .env 读，外部要覆盖必须显式写 CASSIE_MODEL_NAME。
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict

from pydantic_settings import BaseSettings, SettingsConfigDict

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def _read_env_file(path: Path) -> Dict[str, str]:
    data: Dict[str, str] = {}
    if not path.exists():
        return data
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key.strip().upper()] = value.strip().strip('"').strip("'")
    return data


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CASSIE_", extra="ignore")

    # LLM（OpenAI 兼容）
    model_provider: str = "openai"
    api_key: str = ""
    api_base: str = "https://api.deepseek.com/v1"
    model_name: str = "deepseek-chat"
    llm_ssl_verify: bool = True

    # 开关 / 服务
    no_llm: bool = True
    port: int = 8000
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:4173,http://127.0.0.1:4173,"
        "http://localhost:8000,http://127.0.0.1:8000"
    )
    # 决策引擎：auto（ReAct 优先，失败降级 Workflow/规则）/ react / workflow / rule
    engine: str = "auto"

    # ---- 运维（企业部署）----
    # 非空时 /api/* 需要 X-API-Token 或 Authorization: Bearer <token>（探针/指标/健康检查免鉴权）
    api_token: str = ""
    log_level: str = "info"
    # true 时访问日志输出单行 JSON（便于 ELK/Loki 采集）
    log_json: bool = False
    # 请求体大小上限（字节），超出返回 413
    max_body_bytes: int = 2_000_000

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        file_values = _read_env_file(ENV_FILE)
        for key, value in file_values.items():
            field = key.lower()
            if field not in self.model_fields:
                continue
            if os.getenv(f"CASSIE_{key}") is not None:  # 显式 CASSIE_* 覆盖优先
                continue
            current = getattr(self, field)
            if isinstance(current, bool):
                value = value.strip().lower() in ("1", "true", "yes", "on")
            elif isinstance(current, int):
                try:
                    value = int(value)
                except ValueError:
                    continue
            setattr(self, field, value)


settings = Settings()