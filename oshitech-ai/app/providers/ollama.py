from __future__ import annotations

import json
import time
from typing import AsyncIterator, Dict, List

import httpx

from ..config import Settings
from .base import BaseProvider, ChatMessage, LLMResponse, ProviderError


class OllamaProvider(BaseProvider):
    """Primary free, private AI provider backed by Ollama (local or via Cloudflare Tunnel)."""

    name = "ollama"

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model.strip()
        self.timeout = settings.ollama_timeout_seconds
        self.bearer_token = settings.ollama_bearer_token.strip()

    def is_configured(self) -> bool:
        return bool(self.base_url and self.model)

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.bearer_token:
            headers["Authorization"] = f"Bearer {self.bearer_token}"
        return headers

    def _payload(
        self,
        messages: List[ChatMessage],
        *,
        stream: bool,
        temperature: float,
        max_tokens: int,
        json_mode: bool = False,
    ) -> dict:
        payload: dict = {
            "model": self.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": stream,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if json_mode:
            payload["format"] = "json"
        return payload

    async def generate(
        self,
        messages: List[ChatMessage],
        *,
        temperature: float = 0.3,
        max_tokens: int = 800,
        json_mode: bool = False,
    ) -> LLMResponse:
        if not self.is_configured():
            raise ProviderError(self.name, "OLLAMA_BASE_URL or OLLAMA_MODEL is not set.")
        started = time.perf_counter()
        url = f"{self.base_url}/api/chat"
        payload = self._payload(
            messages,
            stream=False,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=json_mode,
        )
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(url, json=payload, headers=self._headers())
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
            text = (data.get("message") or {}).get("content", "").strip()
        except ValueError as exc:
            raise ProviderError(self.name, "Invalid JSON returned by Ollama.") from exc

        if not text:
            raise ProviderError(self.name, "Empty response returned by Ollama.")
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
            raise ProviderError(self.name, "OLLAMA_BASE_URL or OLLAMA_MODEL is not set.")
        url = f"{self.base_url}/api/chat"
        payload = self._payload(
            messages,
            stream=True,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                async with client.stream("POST", url, json=payload, headers=self._headers()) as resp:
                    if resp.status_code >= 400:
                        body = await resp.aread()
                        raise ProviderError(
                            self.name,
                            f"HTTP {resp.status_code}: {body.decode('utf-8', 'ignore')[:300]}",
                            status_code=resp.status_code,
                        )
                    async for line in resp.aiter_lines():
                        if not line.strip():
                            continue
                        try:
                            chunk = json.loads(line)
                        except ValueError:
                            continue
                        piece = (chunk.get("message") or {}).get("content", "")
                        if piece:
                            yield piece
                        if chunk.get("done"):
                            break
        except httpx.HTTPError as exc:
            raise ProviderError(self.name, f"Stream connection failed: {exc}") from exc

    async def health(self) -> dict:
        if not self.is_configured():
            return {"configured": False, "ok": False, "model": self.model, "error": "Not configured"}
        started = time.perf_counter()
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                resp = await client.get(f"{self.base_url}/api/tags", headers=self._headers())
            latency = int((time.perf_counter() - started) * 1000)
            if resp.status_code >= 400:
                return {
                    "configured": True,
                    "ok": False,
                    "model": self.model,
                    "base_url": self.base_url,
                    "latency_ms": latency,
                    "error": f"HTTP {resp.status_code}",
                }
            models = [m.get("name", "") for m in (resp.json().get("models") or [])]
            model_ready = any(
                m == self.model or m.startswith(f"{self.model}:") or self.model.split(":")[0] == m.split(":")[0]
                for m in models
            )
            return {
                "configured": True,
                "ok": True,
                "model": self.model,
                "model_installed": model_ready,
                "installed_models": models[:20],
                "base_url": self.base_url,
                "latency_ms": latency,
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "configured": True,
                "ok": False,
                "model": self.model,
                "base_url": self.base_url,
                "error": str(exc),
            }
