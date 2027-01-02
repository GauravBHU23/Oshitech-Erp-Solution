from __future__ import annotations

import json
import time
from typing import AsyncIterator, Dict, List

import httpx

from ..config import Settings
from .base import BaseProvider, ChatMessage, LLMResponse, ProviderError


class CloudflareWorkersAIProvider(BaseProvider):
    """Fallback 24/7 cloud AI provider using Cloudflare Workers AI free daily tier."""

    name = "cloudflare"

    def __init__(self, settings: Settings) -> None:
        self.account_id = settings.cloudflare_account_id.strip()
        self.api_token = settings.cloudflare_api_token.strip()
        self.model = settings.cloudflare_ai_model.strip()
        self.timeout = settings.cloudflare_timeout_seconds

    def is_configured(self) -> bool:
        return bool(self.account_id and self.api_token and self.model)

    def _url(self) -> str:
        return (
            f"https://api.cloudflare.com/client/v4/accounts/"
            f"{self.account_id}/ai/run/{self.model}"
        )

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_token}",
            "Content-Type": "application/json",
        }

    async def generate(
        self,
        messages: List[ChatMessage],
        *,
        temperature: float = 0.3,
        max_tokens: int = 800,
        json_mode: bool = False,
    ) -> LLMResponse:
        if not self.is_configured():
            raise ProviderError(
                self.name,
                "CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN is not set.",
            )
        started = time.perf_counter()
        payload = {
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(self._url(), json=payload, headers=self._headers())
        except httpx.HTTPError as exc:
            raise ProviderError(self.name, f"Connection failed: {exc}") from exc

        if resp.status_code >= 400:
            raise ProviderError(
                self.name,
                f"HTTP {resp.status_code}: {resp.text[:300]}",
                status_code=resp.status_code,
            )
        try:
            data = resp.json()
        except ValueError as exc:
            raise ProviderError(self.name, "Invalid JSON from Cloudflare Workers AI.") from exc

        if not data.get("success", False):
            raise ProviderError(self.name, f"API error: {data.get('errors')}")

        result = data.get("result") or {}
        raw_resp = result.get("response")
        if isinstance(raw_resp, (dict, list)):
            text = json.dumps(raw_resp, ensure_ascii=False)
        else:
            text = str(raw_resp or "").strip()
        if not text:
            # Some Cloudflare models return OpenAI-compatible choices
            choices = result.get("choices") or []
            if choices:
                content = (choices[0].get("message") or {}).get("content")
                if isinstance(content, (dict, list)):
                    text = json.dumps(content, ensure_ascii=False)
                else:
                    text = str(content or "").strip()
        if not text:
            raise ProviderError(self.name, "Empty response returned by Cloudflare Workers AI.")
        elapsed = int((time.perf_counter() - started) * 1000)
        return LLMResponse(text=text, provider=self.name, model=self.model, latency_ms=elapsed)

    async def stream(
        self,
        messages: List[ChatMessage],
        *,
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> AsyncIterator[str]:
        if not self.is_configured():
            raise ProviderError(
                self.name,
                "CLOUDFLARE_ACCOUNT_ID or CLOUDFLARE_API_TOKEN is not set.",
            )
        payload = {
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream("POST", self._url(), json=payload, headers=self._headers()) as resp:
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        raise ProviderError(
                            self.name,
                            f"HTTP {resp.status_code}: {body.decode('utf-8', 'ignore')[:300]}",
                            status_code=resp.status_code,
                        )
                    async for line in resp.aiter_lines():
                        if not line.startswith("data:"):
                            continue
                        raw = line[5:].strip()
                        if not raw or raw == "[DONE]":
                            break
                        try:
                            chunk = json.loads(raw)
                        except ValueError:
                            continue
                        piece = chunk.get("response") or ""
                        if not piece and chunk.get("choices"):
                            piece = (chunk["choices"][0].get("delta") or {}).get("content") or ""
                        if piece:
                            yield piece
        except httpx.HTTPError as exc:
            raise ProviderError(self.name, f"Stream connection failed: {exc}") from exc

    async def health(self) -> dict:
        if not self.is_configured():
            return {
                "configured": False,
                "ok": False,
                "model": self.model,
                "note": "Set CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN to enable 24/7 cloud fallback.",
            }
        return {
            "configured": True,
            "ok": True,
            "model": self.model,
            "account_id_prefix": f"{self.account_id[:6]}...",
            "note": "Credentials loaded (live inference checked on request to conserve free daily neurons).",
        }
