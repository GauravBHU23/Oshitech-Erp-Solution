from __future__ import annotations

import logging
import time
from typing import Dict, List, Optional, Tuple

import httpx

from .config import Settings

logger = logging.getLogger("oshitech_ai.erp")

_FAILOVER_STATUS_CODES = {502, 503, 504}


class ErpBackendError(Exception):
    """Raised when both Django (primary) and FastAPI (fallback) fail."""


class ErpClient:
    """
    Dual-backend read client for Oshitech ERP.
    Always tries Django FIRST (primary), and falls back to FastAPI ONLY
    on connection failure or 502/503/504 gateway errors.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.backends: Dict[str, str] = {
            "django": settings.django_api_url.rstrip("/"),
            "fastapi": settings.fastapi_api_url.rstrip("/"),
        }
        self.timeout = settings.erp_timeout_seconds

    def _ordered_backends(self) -> List[Tuple[str, str]]:
        names = [n for n in self.settings.erp_backend_order_list if n in self.backends]
        if not names:
            names = ["django", "fastapi"]
        return [(n, self.backends[n]) for n in names if self.backends[n]]

    def _request_headers(self, authorization: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Accept": "application/json",
            # Local Django runs with SECURE_SSL_REDIRECT behind proxy; signal HTTPS so
            # loopback requests to Django receive 200 JSON instead of a 301 redirect.
            "X-Forwarded-Proto": "https",
        }
        if authorization:
            headers["Authorization"] = authorization
        return headers

    async def get_json(
        self,
        path: str,
        *,
        params: Optional[dict] = None,
        authorization: Optional[str] = None,
    ) -> Tuple[str, dict | list]:
        rel = path if path.startswith("/") else f"/{path}"
        headers = self._request_headers(authorization)

        errors: List[str] = []
        for name, base_url in self._ordered_backends():
            url = f"{base_url}{rel}"
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.get(url, params=params, headers=headers)
            except httpx.HTTPError as exc:
                logger.warning("ERP backend '%s' unreachable (%s), trying fallback", name, exc)
                errors.append(f"{name}: {exc}")
                continue

            if resp.status_code in _FAILOVER_STATUS_CODES:
                logger.warning("ERP backend '%s' returned %s, trying fallback", name, resp.status_code)
                errors.append(f"{name}: HTTP {resp.status_code}")
                continue

            if resp.status_code >= 400:
                raise ErpBackendError(f"{name} returned HTTP {resp.status_code}")

            try:
                return name, resp.json()
            except ValueError as exc:
                errors.append(f"{name}: invalid JSON ({exc})")
                continue

        raise ErpBackendError("All ERP backends failed: " + " | ".join(errors))

    async def fetch_public_notices_text(self, limit: int = 5) -> Tuple[Optional[str], str]:
        """Fetch latest public notices & live STRE exam summary from Django (fallback FastAPI)."""
        try:
            backend, data = await self.get_json("/api/v1/public-notices/")
        except ErpBackendError:
            return None, ""

        lines: List[str] = []
        if isinstance(data, dict):
            stre = data.get("stre")
            if isinstance(stre, dict) and stre.get("title"):
                note = f" ({stre['exam_date_note']})" if stre.get("exam_date_note") else ""
                lines.append(
                    f"- Live Exam: {stre.get('title')} ({stre.get('code', '')}) | "
                    f"Exam Date: {stre.get('exam_date', 'TBA')}{note} | "
                    f"Last Date: {stre.get('last_date', 'TBA')} | "
                    f"Fee: Rs {stre.get('fee', 'TBA')}"
                )
            combined = (
                list(data.get("notices") or [])
                + list(data.get("stre_notices") or [])
                + list(data.get("results") or [])
            )
        elif isinstance(data, list):
            combined = data
        else:
            combined = []

        for item in combined[:limit]:
            if not isinstance(item, dict):
                continue
            title = str(item.get("title") or "").strip()
            body = str(item.get("body") or "").strip()[:300]
            date = str(item.get("publish_on") or item.get("created_at") or "").strip()
            if title:
                lines.append(f"- {title} ({date}): {body}" if date else f"- {title}: {body}")
        return backend, "\n".join(lines)

    async def health(self) -> dict:
        ordered = self._ordered_backends()
        statuses: Dict[str, dict] = {}
        active: Optional[str] = None

        for name, base_url in ordered:
            started = time.perf_counter()
            url = f"{base_url}/api/health/"
            try:
                async with httpx.AsyncClient(timeout=4.0) as client:
                    resp = await client.get(url, headers=self._request_headers())
                latency = int((time.perf_counter() - started) * 1000)
                ok = 200 <= resp.status_code < 300
                statuses[name] = {
                    "role": "primary" if name == ordered[0][0] else "fallback",
                    "url": base_url,
                    "ok": ok,
                    "status_code": resp.status_code,
                    "latency_ms": latency,
                }
                if ok and active is None:
                    active = name
            except Exception as exc:  # noqa: BLE001
                statuses[name] = {
                    "role": "primary" if name == ordered[0][0] else "fallback",
                    "url": base_url,
                    "ok": False,
                    "error": str(exc),
                }

        return {
            "order": [n for n, _ in ordered],
            "active_backend": active,
            "backends": statuses,
        }
