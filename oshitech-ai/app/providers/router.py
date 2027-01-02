from __future__ import annotations

import logging
from typing import AsyncIterator, Dict, List, Optional, Tuple

from ..config import Settings
from .base import BaseProvider, ChatMessage, LLMResponse, ProviderError
from .cloudflare import CloudflareWorkersAIProvider
from .ollama import OllamaProvider

logger = logging.getLogger("oshitech_ai.router")


class ProviderRouter:
    """Routes LLM requests through configured providers with automatic failover."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.providers: Dict[str, BaseProvider] = {
            "ollama": OllamaProvider(settings),
            "cloudflare": CloudflareWorkersAIProvider(settings),
        }

    def _ordered_names(self, preferred: Optional[str] = None) -> List[str]:
        names = [n for n in self.settings.provider_order_list if n in self.providers]
        if not names:
            names = ["ollama"]
        # Strictly respect AI_PROVIDER_ORDER: never bypass disabled providers via preferred_provider.
        if preferred and preferred in names:
            names = [preferred] + [n for n in names if n != preferred]
        return names

    async def generate(
        self,
        messages: List[ChatMessage],
        *,
        preferred: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 800,
        json_mode: bool = False,
    ) -> LLMResponse:
        errors: List[str] = []
        for name in self._ordered_names(preferred):
            provider = self.providers[name]
            if not provider.is_configured():
                errors.append(f"{name}: not configured")
                continue
            try:
                return await provider.generate(
                    messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    json_mode=json_mode,
                )
            except ProviderError as exc:
                logger.warning("AI provider failed, trying next fallback: %s", exc)
                errors.append(str(exc))
        raise ProviderError(
            "router",
            "No AI provider could complete the request. " + " | ".join(errors),
            status_code=503,
        )

    async def stream(
        self,
        messages: List[ChatMessage],
        *,
        preferred: Optional[str] = None,
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> Tuple[str, str, AsyncIterator[str]]:
        """
        Resolve the first working provider and yield its first token eagerly so
        fallback still works before SSE headers are committed.
        """
        errors: List[str] = []
        for name in self._ordered_names(preferred):
            provider = self.providers[name]
            if not provider.is_configured():
                errors.append(f"{name}: not configured")
                continue
            gen = provider.stream(messages, temperature=temperature, max_tokens=max_tokens)
            try:
                first_chunk = await gen.__anext__()
            except StopAsyncIteration:
                errors.append(f"{name}: empty stream")
                continue
            except ProviderError as exc:
                logger.warning("AI stream provider failed, trying fallback: %s", exc)
                errors.append(str(exc))
                continue

            model = getattr(provider, "model", name)

            async def _combined(head: str = first_chunk, tail: AsyncIterator[str] = gen) -> AsyncIterator[str]:
                yield head
                async for piece in tail:
                    yield piece

            return name, model, _combined()

        raise ProviderError(
            "router",
            "No AI provider could start streaming. " + " | ".join(errors),
            status_code=503,
        )

    async def health(self) -> dict:
        results = {}
        for name, provider in self.providers.items():
            results[name] = await provider.health()
        return {
            "provider_order": self._ordered_names(),
            "providers": results,
        }
