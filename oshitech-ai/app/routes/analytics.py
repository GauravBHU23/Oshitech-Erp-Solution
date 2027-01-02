from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..config import Settings, get_settings
from ..providers.base import ChatMessage, ProviderError
from ..providers.router import ProviderRouter
from ..schemas import ReportSummaryRequest, ReportSummaryResponse
from ..security import enforce_rate_limit, mask_pii, verify_api_key
from ._helpers import extract_json, language_rule, safe_dict

router = APIRouter(
    prefix="/ai/summarize",
    tags=["Analytics & Summaries"],
    dependencies=[Depends(verify_api_key), Depends(enforce_rate_limit)],
)


@router.post("/report", response_model=ReportSummaryResponse)
async def summarize_report(
    body: ReportSummaryRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
):
    """Turn ERP aggregate metrics JSON into an executive summary for dashboards & scheduled emails."""
    metrics_str = json.dumps(body.metrics, ensure_ascii=False, indent=2)
    masked = False
    if settings.ai_mask_pii:
        metrics_str, masked = mask_pii(metrics_str)

    system = (
        "You are a school operations analyst for Oshitech Education ERP.\n"
        f"{language_rule(body.language)}\n"
        "Summarize ONLY the provided numbers faithfully—never invent statistics.\n"
        "Return ONLY valid JSON: "
        "{\"headline\": string, \"insights\": [string, ...], \"recommended_actions\": [string, ...]}."
    )
    user = (
        f"Report Type: {body.report_type}\n"
        f"Period: {body.period_label}\n"
        f"Metrics JSON:\n{metrics_str}"
    )

    ai_router: ProviderRouter = request.app.state.ai_router
    try:
        res = await ai_router.generate(
            [ChatMessage("system", system), ChatMessage("user", user)],
            preferred=body.preferred_provider,
            temperature=0.2,
            max_tokens=700,
            json_mode=True,
        )
    except ProviderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail=exc.message) from exc

    parsed = safe_dict(extract_json(res.text))
    insights = parsed.get("insights")
    actions = parsed.get("recommended_actions")
    return ReportSummaryResponse(
        headline=str(parsed.get("headline") or f"{body.report_type.title()} summary — {body.period_label}").strip(),
        insights=[str(i).strip() for i in insights if str(i).strip()][:6] if isinstance(insights, list) else [],
        recommended_actions=[str(a).strip() for a in actions if str(a).strip()][:5] if isinstance(actions, list) else [],
        provider=res.provider,
        model=res.model,
        pii_masked=masked,
        latency_ms=res.latency_ms,
    )
