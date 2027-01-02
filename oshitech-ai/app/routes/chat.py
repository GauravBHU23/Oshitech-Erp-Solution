from __future__ import annotations

import json
from typing import AsyncIterator, List, Tuple

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import StreamingResponse

from ..config import Settings, get_settings
from ..erp_client import ErpClient
from ..knowledge.retriever import retriever
from ..providers.base import ChatMessage, ProviderError
from ..providers.router import ProviderRouter
from ..schemas import ChatRequest, ChatResponse, ChatSource
from ..security import enforce_rate_limit, mask_pii, verify_api_key
from ._helpers import language_rule

router = APIRouter(
    prefix="/ai",
    tags=["Chat & RAG"],
    dependencies=[Depends(verify_api_key), Depends(enforce_rate_limit)],
)


async def _prepare_chat_messages(
    body: ChatRequest,
    request: Request,
    settings: Settings,
) -> Tuple[List[ChatMessage], List[ChatSource], bool, str | None]:
    masked = False
    user_message = body.message
    extra_ctx = body.extra_context or ""
    erp_backend_used: str | None = None

    if body.use_live_notices:
        erp_client: ErpClient = request.app.state.erp_client
        erp_backend_used, live_notices = await erp_client.fetch_public_notices_text(limit=5)
        if live_notices:
            extra_ctx = f"{extra_ctx}\n\n[Live Public Notices]\n{live_notices}".strip()

    if settings.ai_mask_pii:
        user_message, m1 = mask_pii(user_message)
        extra_ctx, m2 = mask_pii(extra_ctx)
        masked = m1 or m2

    hits = retriever.search(user_message, scope=body.scope, top_k=3)
    sources = [
        ChatSource(
            id=h["id"],
            title=h["title"],
            category=h["category"],
            score=h["score"],
        )
        for h in hits
    ]

    context_blocks = [
        f"[{h['title']}]\n{h['content']}" for h in hits
    ]
    if extra_ctx.strip():
        context_blocks.append(f"[Additional Portal Context]\n{extra_ctx.strip()}")
    context_text = "\n\n".join(context_blocks) if context_blocks else "No matching reference docs found."

    system_prompt = (
        "You are Oshitech AI, the official helpful assistant for Oshitech Education ERP "
        "and the STRE (Student Talent Recognition Exam) portal.\n"
        f"{language_rule(body.language)}\n"
        "Rules:\n"
        "1. Answer ONLY using the provided Reference Context when mentioning Oshitech/STRE features, routes, or prices.\n"
        "2. If a fact is not in the context, say clearly that you don't have that exact detail and suggest contacting school admin or /support.\n"
        "3. Never ask users for passwords, OTPs, Aadhaar numbers, or card/banking details.\n"
        "4. Keep answers concise, structured, and easy to act on.\n\n"
        f"Reference Context:\n{context_text}"
    )

    messages: List[ChatMessage] = [ChatMessage(role="system", content=system_prompt)]
    for item in body.history[-6:]:
        content = item.content
        if settings.ai_mask_pii:
            content, hm = mask_pii(content)
            masked = masked or hm
        messages.append(ChatMessage(role=item.role, content=content))
    messages.append(ChatMessage(role="user", content=user_message))
    return messages, sources, masked, erp_backend_used


@router.post("/chat", response_model=ChatResponse)
async def chat(
    body: ChatRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    messages, sources, masked, erp_backend_used = await _prepare_chat_messages(body, request, settings)
    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        res = await ai_router.generate(
            messages,
            preferred=body.preferred_provider,
            temperature=0.2,
            max_tokens=600,
        )
    except ProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc

    return ChatResponse(
        reply=res.text,
        provider=res.provider,
        model=res.model,
        pii_masked=masked,
        erp_backend_used=erp_backend_used,
        sources=sources,
        latency_ms=res.latency_ms,
    )


@router.post("/chat/stream")
async def chat_stream(
    body: ChatRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    """Server-Sent Events (SSE) token stream for LiveChatWidget / mobile chat."""
    messages, sources, masked, erp_backend_used = await _prepare_chat_messages(body, request, settings)
    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        provider_name, model_name, token_stream = await ai_router.stream(
            messages,
            preferred=body.preferred_provider,
            temperature=0.2,
            max_tokens=600,
        )
    except ProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=exc.message,
        ) from exc

    async def event_generator() -> AsyncIterator[str]:
        meta = {
            "provider": provider_name,
            "model": model_name,
            "pii_masked": masked,
            "erp_backend_used": erp_backend_used,
            "sources": [s.model_dump() for s in sources],
        }
        yield f"event: meta\ndata: {json.dumps(meta, ensure_ascii=False)}\n\n"
        try:
            async for chunk in token_stream:
                yield f"event: token\ndata: {json.dumps({'text': chunk}, ensure_ascii=False)}\n\n"
        except ProviderError as exc:
            yield f"event: error\ndata: {json.dumps({'detail': exc.message}, ensure_ascii=False)}\n\n"
        yield "event: done\ndata: {}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
