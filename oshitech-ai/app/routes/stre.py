from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..providers.base import ChatMessage, ProviderError
from ..providers.router import ProviderRouter
from ..schemas import McqGenerateRequest, McqGenerateResponse, McqItem
from ..security import enforce_rate_limit, verify_api_key
from ._helpers import extract_json, language_rule

router = APIRouter(
    prefix="/ai/stre",
    tags=["STRE Question Bank AI"],
    dependencies=[Depends(verify_api_key), Depends(enforce_rate_limit)],
)


@router.post("/generate-mcqs", response_model=McqGenerateResponse)
async def generate_stre_mcqs(body: McqGenerateRequest, request: Request):
    """
    Generate structured MCQs aligned with Oshitech STRE question import fields:
    subject, class_band (3-5 | 6-8 | 9-12 | higher), section, question, 4 options, correct_option (A-D), marks.
    """
    system = (
        "You are an exam question setter for India's STRE (Student Talent Recognition Exam).\n"
        f"{language_rule(body.language)}\n"
        "Create factually accurate, unambiguous multiple-choice questions with EXACTLY 4 distinct options.\n"
        "Return ONLY valid JSON object:\n"
        "{\"questions\": [{\"question\": string, \"options\": [string, string, string, string], "
        "\"correct_option\": \"A\"|\"B\"|\"C\"|\"D\", \"explanation\": string}]}"
    )
    user = (
        f"Subject: {body.subject}\n"
        f"Class Band: {body.class_band}\n"
        f"Section: {body.section}\n"
        f"Topic: {body.topic}\n"
        f"Difficulty: {body.difficulty}\n"
        f"Count: {body.count} questions"
    )

    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        res = await ai_router.generate(
            [ChatMessage("system", system), ChatMessage("user", user)],
            preferred=body.preferred_provider,
            temperature=0.35,
            max_tokens=1600,
            json_mode=True,
        )
    except ProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

    parsed = extract_json(res.text)
    raw_items = parsed.get("questions") if isinstance(parsed, dict) else (parsed if isinstance(parsed, list) else None)
    valid_items: List[McqItem] = []

    if isinstance(raw_items, list):
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            opts = item.get("options")
            ans = str(item.get("correct_option") or "").strip().upper()[:1]
            q_text = str(item.get("question") or "").strip()
            if not q_text or not isinstance(opts, list) or len(opts) != 4 or ans not in {"A", "B", "C", "D"}:
                continue
            valid_items.append(
                McqItem(
                    subject=body.subject,
                    class_band=body.class_band,
                    section=body.section,
                    question=q_text,
                    options=[str(o).strip() for o in opts],
                    correct_option=ans,  # type: ignore[arg-type]
                    marks=body.marks_per_question,
                    explanation=str(item.get("explanation") or "").strip(),
                )
            )

    return McqGenerateResponse(
        questions=valid_items[: body.count],
        raw_fallback=None if valid_items else res.text,
        provider=res.provider,
        model=res.model,
        latency_ms=res.latency_ms,
    )
