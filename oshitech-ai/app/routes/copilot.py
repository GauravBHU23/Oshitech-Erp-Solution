from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field

from ..config import Settings, get_settings
from ..mcp_client import CURATED_READ_TOOLS, McpClientError, OshitechMcpClient, is_read_only_tool
from ..providers.base import ChatMessage, ProviderError
from ..providers.router import ProviderRouter
from ..schemas import Language
from ..security import enforce_rate_limit, mask_pii, verify_api_key
from ._helpers import extract_json, language_rule, safe_dict

router = APIRouter(
    prefix="/ai",
    tags=["Live ERP Copilot (MCP)"],
    dependencies=[Depends(verify_api_key), Depends(enforce_rate_limit)],
)


class CopilotRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1500)
    language: Language = "hinglish"
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None
    # Optional manual override to call a specific read-only tool suffix
    force_tool: Optional[str] = Field(default=None, max_length=80)
    force_args: Optional[Dict[str, Any]] = None


class CopilotResponse(BaseModel):
    answer: str
    mode: Literal["read_executed", "requires_confirmation", "no_tool_matched"]
    tool_selected: Optional[str] = None
    tool_args: Dict[str, Any] = Field(default_factory=dict)
    backend_used: Optional[str] = None
    data_preview: Optional[str] = None
    provider: str
    model: str
    pii_masked: bool = False
    latency_ms: int


def _tool_catalog_text() -> str:
    return "\n".join(f"- {name}: {desc}" for name, desc in CURATED_READ_TOOLS.items())


@router.get("/copilot/tools")
async def list_copilot_tools():
    return {
        "backend_priority": ["django", "fastapi"],
        "read_only_tools": [
            {"tool": name, "description": desc}
            for name, desc in CURATED_READ_TOOLS.items()
        ],
    }


@router.post("/copilot", response_model=CopilotResponse)
async def erp_copilot(
    body: CopilotRequest,
    request: Request,
    x_erp_token: Optional[str] = Header(default=None, alias="X-ERP-Token"),
    settings: Settings = Depends(get_settings),
):
    """
    Live ERP Copilot powered by OshitechMCPServer (:8100).
    1. LLM picks the best tool (or detects a write action needing confirmation).
    2. If read-only -> executes via Django PRIMARY (fallback FastAPI) using caller's X-ERP-Token.
    3. LLM summarizes the live ERP response faithfully in Hinglish/English/Hindi.
    """
    started = time.perf_counter()
    question = body.question
    masked = False
    if settings.ai_mask_pii:
        question, masked = mask_pii(question)

    ai_router: ProviderRouter = request.app.state.ai_router
    mcp_client: OshitechMcpClient = request.app.state.mcp_client

    # Step 1: Select tool (unless caller forced one)
    tool_name: Optional[str] = None
    tool_args: Dict[str, Any] = {}
    requires_confirmation = False
    provider_name = ""
    model_name = ""

    if body.force_tool:
        tool_name = body.force_tool.strip()
        tool_args = body.force_args or {}
        if not is_read_only_tool(tool_name):
            requires_confirmation = True
    else:
        planner_sys = (
            "You are the tool planner for Oshitech Education ERP.\n"
            "Given the user's question, pick the single best READ-ONLY tool from the list below.\n"
            "If the user is asking to CREATE, UPDATE, DELETE, PUBLISH, APPROVE, REJECT, RECORD PAYMENT, "
            "UNDO, REVOKE, or SEND EMAIL, set \"requires_confirmation\": true and do NOT pick a write tool.\n"
            "If no tool matches, set \"tool\": null.\n"
            "Return ONLY valid JSON: "
            "{\"tool\": string|null, \"args\": object, \"requires_confirmation\": boolean, \"reason\": string}.\n\n"
            f"Available Read-Only Tools:\n{_tool_catalog_text()}"
        )
        try:
            plan_res = await ai_router.generate(
                [ChatMessage("system", planner_sys), ChatMessage("user", question)],
                preferred=body.preferred_provider,
                temperature=0.0,
                max_tokens=300,
                json_mode=True,
            )
            provider_name, model_name = plan_res.provider, plan_res.model
        except ProviderError as exc:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

        plan = safe_dict(extract_json(plan_res.text))
        raw_tool = plan.get("tool")
        if raw_tool and isinstance(raw_tool, str):
            tool_name = raw_tool.strip()
        if isinstance(plan.get("args"), dict):
            tool_args = plan["args"]
        requires_confirmation = bool(plan.get("requires_confirmation")) or (
            bool(tool_name) and not is_read_only_tool(tool_name)
        )

    # Guardrail: NEVER auto-execute write actions
    if requires_confirmation:
        return CopilotResponse(
            answer=(
                "Ye action ERP data ko modify karega (write/delete/publish/payment). "
                "Safety ke liye AI isko automatically execute nahi karta. "
                "Please Oshitech ERP portal mein jaakar manually review aur confirm karein."
            ),
            mode="requires_confirmation",
            tool_selected=tool_name,
            tool_args=tool_args,
            provider=provider_name or "guardrail",
            model=model_name or "safety-policy",
            pii_masked=masked,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    if not tool_name:
        return CopilotResponse(
            answer=(
                "Mujhe is sawal ke liye koi matching read-only ERP tool nahi mila. "
                "Try poocho: 'Overdue fees summary batao', 'Admin overview dikhao', "
                "'Pending leave requests', ya 'STRE dashboard status'."
            ),
            mode="no_tool_matched",
            provider=provider_name or "router",
            model=model_name or "none",
            pii_masked=masked,
            latency_ms=int((time.perf_counter() - started) * 1000),
        )

    if not x_erp_token or not x_erp_token.strip():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-ERP-Token header is required to fetch live ERP data from OshitechMCPServer.",
        )

    # Step 2: Execute read-only tool via MCP (Django primary -> FastAPI fallback)
    try:
        backend_used, full_tool_name, raw_data = await mcp_client.call_tool(
            tool_name,
            tool_args,
            erp_token=x_erp_token,
        )
    except McpClientError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc

    data_for_llm = raw_data[:6000]
    if settings.ai_mask_pii:
        data_for_llm, dm = mask_pii(data_for_llm)
        masked = masked or dm

    # Step 3: Summarize live ERP data cleanly
    synth_sys = (
        "You are Oshitech AI ERP Copilot.\n"
        f"{language_rule(body.language)}\n"
        "Answer the user's question strictly using the Live ERP Data JSON below. "
        "Quote exact numbers and totals faithfully. Never invent missing fields. "
        "Keep it concise and readable with short bullets."
    )
    synth_user = (
        f"Question: {question}\n"
        f"Tool Used: {full_tool_name}\n"
        f"Live ERP Data:\n{data_for_llm}"
    )
    try:
        final_res = await ai_router.generate(
            [ChatMessage("system", synth_sys), ChatMessage("user", synth_user)],
            preferred=body.preferred_provider,
            temperature=0.15,
            max_tokens=700,
        )
    except ProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

    return CopilotResponse(
        answer=final_res.text,
        mode="read_executed",
        tool_selected=full_tool_name,
        tool_args=tool_args,
        backend_used=backend_used,
        data_preview=data_for_llm[:1500],
        provider=final_res.provider,
        model=final_res.model,
        pii_masked=masked,
        latency_ms=int((time.perf_counter() - started) * 1000),
    )
