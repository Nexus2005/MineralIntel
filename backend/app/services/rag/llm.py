"""Pluggable LLM provider layer.

The app must work WITHOUT the AI layer (Master Contract §5). `get_provider()`
returns None when no provider is configured, and every failure mode — missing
config, unreachable endpoint, timeout, auth error — raises LLMError subclasses
that callers translate into the documented fallback response. No fake text is
ever generated here.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from app.core.config import settings


@dataclass
class Completion:
    text: str
    model: str
    latency_ms: int


class LLMError(Exception):
    """Base class: callers catch this to degrade gracefully."""


class LLMUnavailableError(LLMError):
    """Endpoint unreachable / timeout — retrying later may help."""


class LLMConfigError(LLMError):
    """Bad key or invalid request — retrying will not help."""


class LLMProvider(ABC):
    """Minimal chat-completions contract, OpenAI-compatible wire format."""

    name: str = "base"

    @abstractmethod
    def complete(self, *, system: str, user: str, max_tokens: int = 900) -> Completion:
        """One-shot completion. Raises LLMError subclasses; never fabricates."""


class OpenAICompatibleProvider(LLMProvider):
    """Works with DeepSeek, tokenharbor, OpenAI, or any /chat/completions API."""

    def __init__(self, *, name: str, base_url: str, api_key: str, model: str) -> None:
        if not api_key:
            raise LLMConfigError(f"{name}: missing API key")
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model

    def complete(self, *, system: str, user: str, max_tokens: int = 900) -> Completion:
        url = f"{self.base_url}/chat/completions"
        headers = {"Authorization": f"Bearer {self.api_key}"}
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.2,
        }
        started = time.monotonic()
        try:
            response = httpx.post(
                url, headers=headers, json=payload, timeout=settings.llm_timeout_seconds
            )
        except httpx.TimeoutException as exc:
            raise LLMUnavailableError(f"{self.name}: timeout after {settings.llm_timeout_seconds}s") from exc
        except httpx.HTTPError as exc:
            raise LLMUnavailableError(f"{self.name}: unreachable: {type(exc).__name__}") from exc

        if response.status_code == 401 or response.status_code == 403:
            raise LLMConfigError(f"{self.name}: auth rejected (HTTP {response.status_code})")
        if response.status_code == 429:
            raise LLMUnavailableError(f"{self.name}: rate limited (HTTP 429)")
        if response.status_code >= 400:
            raise LLMConfigError(f"{self.name}: HTTP {response.status_code}")

        try:
            body = response.json()
            text = body["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError) as exc:
            raise LLMUnavailableError(f"{self.name}: malformed response body") from exc
        if not isinstance(text, str) or not text.strip():
            raise LLMUnavailableError(f"{self.name}: empty completion")
        return Completion(
            text=text.strip(),
            model=str(body.get("model", self.model)),
            latency_ms=int((time.monotonic() - started) * 1000),
        )


def get_provider() -> LLMProvider | None:
    """Return a configured provider, or None when unset/invalid.

    A bad config logs nothing sensitive and yields None so the API can answer
    with the documented ai_unavailable fallback instead of crashing.
    """
    if not settings.llm_api_key or not settings.llm_base_url or not settings.llm_model:
        return None
    try:
        return OpenAICompatibleProvider(
            name=settings.llm_provider or "openai-compatible",
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
        )
    except LLMConfigError:
        return None
