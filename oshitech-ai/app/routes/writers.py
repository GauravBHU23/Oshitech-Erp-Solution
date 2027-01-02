from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..config import Settings, get_settings
from ..providers.base import ChatMessage, ProviderError
from ..providers.router import ProviderRouter
from ..schemas import (
    HomeworkDraftRequest,
    HomeworkDraftResponse,
    NoticeDraftRequest,
    NoticeDraftResponse,
    RemarksRequest,
    RemarksResponse,
    SupportReplyRequest,
    SupportReplyResponse,
    TranslateRequest,
    TranslateResponse,
)
from ..security import enforce_rate_limit, mask_pii, verify_api_key
from ._helpers import extract_json, language_rule, safe_dict

router = APIRouter(
    prefix="/ai",
    tags=["Writers & Translation"],
    dependencies=[Depends(verify_api_key), Depends(enforce_rate_limit)],
)


@router.post("/draft/notice", response_model=NoticeDraftResponse)
async def draft_notice(
    body: NoticeDraftRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    topic = body.topic
    masked = False
    if settings.ai_mask_pii:
        topic, masked = mask_pii(topic)

    system = (
        "You are an expert school communication writer for Indian schools using Oshitech ERP.\n"
        f"{language_rule(body.language)}\n"
        "Return ONLY valid JSON with keys: {\"title\": string, \"body\": string}. "
        "No markdown fences or extra text."
    )
    user = (
        f"School: {body.school_name}\n"
        f"Category: {body.category}\n"
        f"Audience: {body.audience}\n"
        f"Class: {body.class_level or 'All classes'}\n"
        f"Key Date: {body.key_date or 'Not specified'}\n"
        f"Tone: {body.tone}\n"
        f"Topic: {topic}"
    )

    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        res = await ai_router.generate(
            [ChatMessage("system", system), ChatMessage("user", user)],
            preferred=body.preferred_provider,
            temperature=0.4,
            max_tokens=700,
            json_mode=True,
        )
    except ProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

    parsed = safe_dict(extract_json(res.text))
    title = str(parsed.get("title") or f"{body.category.title()}: {topic[:60]}").strip()
    notice_body = str(parsed.get("body") or res.text).strip()
    return NoticeDraftResponse(
        title=title,
        body=notice_body,
        provider=res.provider,
        model=res.model,
        pii_masked=masked,
        latency_ms=res.latency_ms,
    )


@router.post("/draft/support-reply", response_model=SupportReplyResponse)
async def draft_support_reply(
    body: SupportReplyRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    subject = body.ticket_subject
    message = body.ticket_message
    masked = False
    if settings.ai_mask_pii:
        subject, m1 = mask_pii(subject)
        message, m2 = mask_pii(message)
        masked = m1 or m2

    system = (
        "You are a support lead for Oshitech Education ERP & STRE exam portal.\n"
        f"{language_rule(body.language)}\n"
        "Draft a concise, polite admin reply. Never promise refunds/marks changes without team verification. "
        "Never ask for passwords, OTPs, or raw Aadhaar.\n"
        "Return ONLY valid JSON: "
        "{\"suggested_reply\": string, \"detected_intent\": string, \"suggested_priority\": \"low\"|\"medium\"|\"high\"}."
    )
    user = (
        f"Portal: {body.portal}\nCategory: {body.category}\nTone: {body.tone}\n"
        f"Subject: {subject}\nMessage: {message}"
    )

    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        res = await ai_router.generate(
            [ChatMessage("system", system), ChatMessage("user", user)],
            preferred=body.preferred_provider,
            temperature=0.25,
            max_tokens=600,
            json_mode=True,
        )
    except ProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

    parsed = safe_dict(extract_json(res.text))
    prio = str(parsed.get("suggested_priority") or "medium").lower()
    if prio not in {"low", "medium", "high"}:
        prio = "medium"

    return SupportReplyResponse(
        suggested_reply=str(parsed.get("suggested_reply") or res.text).strip(),
        detected_intent=str(parsed.get("detected_intent") or body.category or "general").strip(),
        suggested_priority=prio,  # type: ignore[arg-type]
        provider=res.provider,
        model=res.model,
        pii_masked=masked,
        latency_ms=res.latency_ms,
    )


@router.post("/draft/homework", response_model=HomeworkDraftResponse)
async def draft_homework(body: HomeworkDraftRequest, request: Request):
    system = (
        "You are an experienced school teacher creating clear, age-appropriate homework.\n"
        f"{language_rule(body.language)}\n"
        "Return ONLY valid JSON: "
        "{\"title\": string, \"instructions\": string, \"practice_questions\": [string, ...]}."
    )
    quiz_line = "Include 5 short practice questions." if body.include_quiz else "Leave practice_questions as []."
    user = (
        f"Class: {body.class_level}\nSubject: {body.subject}\nTopic: {body.topic}\n"
        f"Difficulty: {body.difficulty}\n{quiz_line}"
    )

    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        res = await ai_router.generate(
            [ChatMessage("system", system), ChatMessage("user", user)],
            preferred=body.preferred_provider,
            temperature=0.45,
            max_tokens=800,
            json_mode=True,
        )
    except ProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

    parsed = safe_dict(extract_json(res.text))
    raw_qs = parsed.get("practice_questions")
    questions = [str(q).strip() for q in raw_qs if str(q).strip()][:10] if isinstance(raw_qs, list) else []

    return HomeworkDraftResponse(
        title=str(parsed.get("title") or f"{body.subject}: {body.topic}").strip(),
        instructions=str(parsed.get("instructions") or res.text).strip(),
        practice_questions=questions,
        provider=res.provider,
        model=res.model,
        latency_ms=res.latency_ms,
    )


@router.post("/draft/remarks", response_model=RemarksResponse)
async def draft_report_card_remarks(body: RemarksRequest, request: Request):
    system = (
        "You write encouraging, constructive report card remarks for school students.\n"
        f"{language_rule(body.language)}\n"
        "Keep the remark to 2-3 crisp sentences suitable for printing on a report card.\n"
        "Return ONLY valid JSON: {\"remark\": string, \"next_steps\": [string, string, string]}."
    )
    user = (
        f"Student: {body.student_name}\n"
        f"Class: {body.class_level or 'N/A'}\n"
        f"Overall Percentage: {body.percentage}%\n"
        f"Attendance: {body.attendance_percentage if body.attendance_percentage is not None else 'N/A'}%\n"
        f"Strong Subjects: {', '.join(body.strong_subjects) or 'None listed'}\n"
        f"Needs Improvement: {', '.join(body.weak_subjects) or 'None listed'}"
    )

    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        res = await ai_router.generate(
            [ChatMessage("system", system), ChatMessage("user", user)],
            preferred=body.preferred_provider,
            temperature=0.35,
            max_tokens=450,
            json_mode=True,
        )
    except ProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

    parsed = safe_dict(extract_json(res.text))
    raw_steps = parsed.get("next_steps")
    steps = [str(s).strip() for s in raw_steps if str(s).strip()][:5] if isinstance(raw_steps, list) else []

    return RemarksResponse(
        remark=str(parsed.get("remark") or res.text).strip(),
        next_steps=steps,
        provider=res.provider,
        model=res.model,
        latency_ms=res.latency_ms,
    )


@router.post("/translate", response_model=TranslateResponse)
async def translate_text(
    body: TranslateRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    text = body.text
    masked = False
    if settings.ai_mask_pii:
        text, masked = mask_pii(text)

    system = (
        "You are an accurate translator for an Indian school ERP system. "
        f"{language_rule(body.target_language)} "
        "Translate only the user's text faithfully, preserving dates, numbers, and placeholders like {exam_date}. "
        "Do not add commentary."
    )
    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        res = await ai_router.generate(
            [ChatMessage("system", system), ChatMessage("user", text)],
            preferred=body.preferred_provider,
            temperature=0.1,
            max_tokens=1000,
        )
    except ProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

    return TranslateResponse(
        translated_text=res.text,
        target_language=body.target_language,
        provider=res.provider,
        model=res.model,
        pii_masked=masked,
        latency_ms=res.latency_ms,
    )
