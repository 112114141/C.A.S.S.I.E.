"""CASSIE 配置（环境变量）。字段与 .env.example 对齐。"""
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False, extra="ignore")

    # LLM（OpenAI 兼容；DeepSeek 为例）
    model_provider: str = "openai"
    api_key: str = ""
    api_base: str = "https://api.deepseek.com/v1"
    model_name: str = "deepseek-chat"
    llm_ssl_verify: bool = True

    # 开关 / 服务
    no_llm: bool = True          # True = 走降级（不调 LLM），开发期默认
    port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"


settings = Settings()
