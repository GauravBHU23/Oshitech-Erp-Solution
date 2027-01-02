from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Server
    ai_env: str = "development"
    ai_host: str = "127.0.0.1"
    ai_port: int = 8200
    ai_log_level: str = "INFO"
    ai_cors_origins: str = "http://localhost:3000,https://oshitech.in"
    ai_service_api_key: str = ""
    ai_rate_limit_per_minute: int = 30

    # ERP backend routing (Django PRIMARY, FastAPI fallback)
    erp_backend_order: str = "django,fastapi"
    django_api_url: str = "http://127.0.0.1:8000"
    fastapi_api_url: str = "http://127.0.0.1:8001"
    erp_timeout_seconds: float = 8.0

    # Provider routing order (comma-separated: ollama,cloudflare)
    ai_provider_order: str = "ollama,cloudflare"

    # Primary: Ollama (local / own VPS / Cloudflare Tunnel)
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:3b"
    ollama_timeout_seconds: float = 90.0
    ollama_bearer_token: str = ""

    # Fallback: Cloudflare Workers AI (24/7 free daily tier)
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""
    cloudflare_ai_model: str = "@cf/meta/llama-3.1-8b-instruct"
    cloudflare_timeout_seconds: float = 60.0

    # Oshitech MCP Server (Live ERP Copilot bridge)
    mcp_server_url: str = "http://127.0.0.1:8100"
    mcp_api_key: str = ""
    mcp_timeout_seconds: float = 20.0

    # Privacy
    ai_mask_pii: bool = True

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ai_cors_origins.split(",") if o.strip()]

    @property
    def erp_backend_order_list(self) -> List[str]:
        return [b.strip().lower() for b in self.erp_backend_order.split(",") if b.strip()]

    @property
    def provider_order_list(self) -> List[str]:
        return [p.strip().lower() for p in self.ai_provider_order.split(",") if p.strip()]

    @property
    def is_production(self) -> bool:
        return self.ai_env.strip().lower() in {"prod", "production"}


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
