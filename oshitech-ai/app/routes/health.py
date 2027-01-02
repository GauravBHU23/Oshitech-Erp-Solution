from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from ..config import Settings, get_settings
from ..erp_client import ErpClient
from ..mcp_client import OshitechMcpClient
from ..providers.router import ProviderRouter
from ..security import verify_api_key

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health(settings: Settings = Depends(get_settings)):
    return {
        "status": "ok",
        "service": "oshitech-ai",
        "env": settings.ai_env,
        "erp_backend_order": settings.erp_backend_order_list,
        "provider_order": settings.provider_order_list,
        "ollama_model": settings.ollama_model,
        "cloudflare_configured": bool(
            settings.cloudflare_account_id.strip() and settings.cloudflare_api_token.strip()
        ),
        "pii_masking": settings.ai_mask_pii,
    }


@router.get("/providers/status", dependencies=[Depends(verify_api_key)])
async def providers_status(request: Request):
    ai_router: ProviderRouter = request.app.state.ai_router
    return await ai_router.health()


@router.get("/erp/status", dependencies=[Depends(verify_api_key)])
async def erp_status(request: Request):
    erp_client: ErpClient = request.app.state.erp_client
    return await erp_client.health()


@router.get("/erp/mcp-status", dependencies=[Depends(verify_api_key)])
async def mcp_status(request: Request):
    mcp_client: OshitechMcpClient = request.app.state.mcp_client
    return await mcp_client.health()
