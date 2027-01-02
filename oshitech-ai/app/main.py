from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .erp_client import ErpClient
from .mcp_client import OshitechMcpClient
from .providers.router import ProviderRouter
from .routes import analytics, chat, copilot, health, stre, ui, writers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app() -> FastAPI:
    settings = get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.ai_router = ProviderRouter(settings)
        app.state.erp_client = ErpClient(settings)
        app.state.mcp_client = OshitechMcpClient(settings)
        yield

    app = FastAPI(
        title="Oshitech AI Service",
        version="1.0.0",
        description=(
            "Self-contained AI microservice for Oshitech Education ERP & STRE. "
            "Primary: Cloudflare Workers AI / Ollama fallback."
        ),
        docs_url=None if settings.is_production else "/docs",
        redoc_url=None if settings.is_production else "/redoc",
        openapi_url=None if settings.is_production else "/openapi.json",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-AI-API-Key", "X-ERP-Token", "Authorization"],
    )

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self' 'unsafe-inline'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
            "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'",
        )
        return response

    app.include_router(ui.router)
    app.include_router(health.router)
    app.include_router(chat.router)
    app.include_router(copilot.router)
    app.include_router(writers.router)
    app.include_router(stre.router)
    app.include_router(analytics.router)
    return app


app = create_app()
