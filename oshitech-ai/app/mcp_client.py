from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, List, Optional, Tuple

import httpx

from .config import Settings

logger = logging.getLogger("oshitech_ai.mcp")

# Strict safety allowlist: ONLY read-only ERP queries may execute automatically.
_READ_PREFIXES = ("list_", "get_", "search_", "export_", "verify_", "health_")

# Curated catalog of high-value ERP read tools (suffixes shared identically by django_* & fastapi_*).
CURATED_READ_TOOLS: Dict[str, str] = {
    "get_admin_analytics_overview": "School-wide KPIs: students, teachers, 30-day attendance rate, fees collected/invoiced, avg marks.",
    "get_fee_invoice_summary": "Fee summary: total billed, collected, pending balance, overdue count. Optional args: classroom, status.",
    "list_fee_invoices": "List fee invoices. Optional args: status (pending/overdue/paid/partial), search, page.",
    "get_fee_collection_analytics": "Fee collection totals/analytics. Optional args: from, to (YYYY-MM-DD).",
    "list_fee_payments": "List recent fee payments. Optional args: page, search.",
    "get_attendance_summary": "Monthly/overall attendance summary. Optional args: classroom, month (YYYY-MM).",
    "list_attendance": "List daily attendance records. Optional args: date (YYYY-MM-DD), classroom, student.",
    "search_students": "Search students. Optional args: search, classroom, class_level, page.",
    "list_teachers": "List teachers in the school. Optional args: search, page.",
    "list_classrooms": "List classrooms/sections. Optional args: page.",
    "list_exams": "List school exams. Optional args: page.",
    "list_exam_results": "List exam results. Optional args: exam, student, page.",
    "list_notices": "List school notices. Optional args: audience, page.",
    "list_leave_requests": "List leave requests. Optional args: status (pending/approved/rejected), page.",
    "list_registration_requests": "List pending/approved student & teacher self-registration requests. Optional args: status.",
    "list_support_requests": "List ERP support inbox tickets. Optional args: status, page.",
    "list_security_alerts": "List active security alerts. Optional args: page.",
    "list_audit_logs": "List recent audit logs. Optional args: action, search, page.",
    "get_stre_dashboard_analytics": "STRE exam dashboard totals (registrations, paid, pending, revenue, admit cards).",
    "list_stre_registrations": "List STRE candidate registrations. Optional args: status, search, page.",
    "get_stre_online_monitor": "Live STRE online exam monitor counts and sessions.",
    "list_stre_support_tickets": "List STRE support tickets & answer-key objections. Optional args: status, page.",
    "list_stre_exams": "List STRE exams and fees configuration.",
    "get_subscription_me": "Current school subscription plan, expiry, and enabled modules.",
}


def is_read_only_tool(tool_name: str) -> bool:
    """Return True strictly for read-only MCP tools (after stripping django_/fastapi_ prefix)."""
    suffix = tool_name
    for prefix in ("django_", "fastapi_"):
        if suffix.startswith(prefix):
            suffix = suffix[len(prefix) :]
            break
    return suffix.startswith(_READ_PREFIXES)


def _strip_prefix(tool_name: str) -> str:
    for prefix in ("django_", "fastapi_"):
        if tool_name.startswith(prefix):
            return tool_name[len(prefix) :]
    return tool_name


def _parse_mcp_response(resp: httpx.Response) -> dict:
    """Parse Streamable HTTP MCP response (handles both JSON and text/event-stream)."""
    ctype = (resp.headers.get("content-type") or "").lower()
    if "text/event-stream" in ctype:
        last_data = None
        for line in resp.text.splitlines():
            if line.startswith("data:"):
                raw = line[5:].strip()
                if raw:
                    last_data = raw
        if last_data is None:
            raise ValueError("Empty SSE response from MCP server.")
        return json.loads(last_data)
    return resp.json()


class McpClientError(Exception):
    """Raised when OshitechMCPServer is unreachable or rejects a request."""


class OshitechMcpClient:
    """
    Lightweight Streamable HTTP client for OshitechMCPServer (:8100).
    Always tries Django tools FIRST (django_*), then FastAPI tools (fastapi_*) on failure.
    Never stores user ERP JWTs — always forwarded per request.
    """

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.mcp_server_url.rstrip("/")
        self.mcp_api_key = settings.mcp_api_key.strip()
        self.timeout = settings.mcp_timeout_seconds
        self.backend_order = [
            b for b in settings.erp_backend_order_list if b in {"django", "fastapi"}
        ] or ["django", "fastapi"]

    def _headers(self, erp_token: Optional[str] = None) -> Dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self.mcp_api_key:
            headers["X-MCP-API-Key"] = self.mcp_api_key
        if erp_token:
            token = erp_token.strip()
            if token.lower().startswith("bearer "):
                headers["Authorization"] = token
            else:
                headers["Authorization"] = f"Bearer {token}"
                headers["X-ERP-Token"] = token
        return headers

    async def health(self) -> dict:
        if not self.base_url:
            return {"configured": False, "ok": False, "error": "MCP_SERVER_URL not set"}
        started = time.perf_counter()
        try:
            headers = {"X-MCP-API-Key": self.mcp_api_key} if self.mcp_api_key else {}
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(f"{self.base_url}/health", headers=headers)
            latency = int((time.perf_counter() - started) * 1000)
            ok = 200 <= resp.status_code < 300
            data = resp.json() if ok else {}
            return {
                "configured": True,
                "ok": ok,
                "url": self.base_url,
                "latency_ms": latency,
                "status_code": resp.status_code,
                "backends": data.get("backends"),
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "configured": True,
                "ok": False,
                "url": self.base_url,
                "error": str(exc),
                "note": "Start OshitechMCPServer on port 8100 to enable live ERP Copilot.",
            }

    async def call_tool(
        self,
        tool_suffix: str,
        arguments: Dict[str, Any],
        *,
        erp_token: Optional[str] = None,
    ) -> Tuple[str, str, Any]:
        """
        Execute a READ-ONLY MCP tool trying Django primary first, then FastAPI fallback.
        Returns (backend_name, full_tool_name, result_payload).
        """
        suffix = _strip_prefix(tool_suffix)
        if not is_read_only_tool(suffix):
            raise McpClientError(
                f"Blocked write tool '{suffix}': human confirmation is required."
            )

        errors: List[str] = []
        headers = self._headers(erp_token)
        mcp_url = f"{self.base_url}/mcp"

        for backend in self.backend_order:
            full_name = f"{backend}_{suffix}"
            rpc_body = {
                "jsonrpc": "2.0",
                "id": int(time.time() * 1000),
                "method": "tools/call",
                "params": {
                    "name": full_name,
                    "arguments": arguments or {},
                },
            }
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    resp = await client.post(mcp_url, json=rpc_body, headers=headers)
            except httpx.HTTPError as exc:
                logger.warning("MCP call failed on %s: %s", full_name, exc)
                errors.append(f"{full_name}: {exc}")
                continue

            if resp.status_code in {401, 403}:
                raise McpClientError(
                    f"MCP auth failed (HTTP {resp.status_code}). Check ERP token / MCP_API_KEY."
                )
            if resp.status_code >= 400:
                errors.append(f"{full_name}: HTTP {resp.status_code}")
                continue

            try:
                envelope = _parse_mcp_response(resp)
            except ValueError as exc:
                errors.append(f"{full_name}: invalid MCP response ({exc})")
                continue

            if envelope.get("error"):
                errors.append(f"{full_name}: {envelope['error']}")
                continue

            result = envelope.get("result") or {}
            if result.get("isError"):
                err_txt = _extract_mcp_text(result)
                # Auth errors should stop immediately rather than retry fallback
                if "401" in err_txt or "403" in err_txt or "Unauthorized" in err_txt:
                    raise McpClientError(f"{full_name}: {err_txt[:300]}")
                errors.append(f"{full_name}: {err_txt[:200]}")
                continue

            return backend, full_name, _extract_mcp_text(result)

        raise McpClientError("All MCP backends failed: " + " | ".join(errors))


def _extract_mcp_text(result: dict) -> str:
    content = result.get("content")
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("text"):
                parts.append(str(item["text"]))
        if parts:
            return "\n".join(parts)
    if "structuredContent" in result:
        return json.dumps(result["structuredContent"], ensure_ascii=False)
    return json.dumps(result, ensure_ascii=False)
