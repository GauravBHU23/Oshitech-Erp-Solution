from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import AsyncIterator, List, Optional


class ProviderError(Exception):
    """Raised when an AI provider fails or is not configured."""

    def __init__(self, provider: str, message: str, status_code: Optional[int] = None) -> None:
        super().__init__(f"[{provider}] {message}")
        self.provider = provider
        self.message = message
        self.status_code = status_code


@dataclass
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    latency_ms: int


class BaseProvider(ABC):
    name: str

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True if this provider has the minimal config required to run."""

    @abstractmethod
    async def generate(
        self,
        messages: List[ChatMessage],
        *,
        temperature: float = 0.3,
        max_tokens: int = 800,
        json_mode: bool = False,
    ) -> LLMResponse:
        """Run a non-streaming chat completion."""

    @abstractmethod
    async def stream(
        self,
        messages: List[ChatMessage],
        *,
        temperature: float = 0.3,
        max_tokens: int = 800,
    ) -> AsyncIterator[str]:
        """Yield generated text chunks as they arrive."""

    @abstractmethod
    async def health(self) -> dict:
        """Return live connectivity status for diagnostics."""
