"""Adapter for OpenAI-compatible chat-completions endpoints."""

from __future__ import annotations

import os
from typing import Any

import httpx

from realisticeval.app.core.schemas import GenerationConfig, Message
from realisticeval.app.providers.base import BaseModelProvider, ProviderError


class OpenAICompatibleProvider(BaseModelProvider):
    """Call any API implementing the OpenAI chat-completions contract."""

    name = "openai-compatible"
    supports_tools = True

    def __init__(
        self,
        model: str,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 60.0,
    ) -> None:
        self.model = model
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        resolved_base_url = base_url or os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1"
        self.base_url = resolved_base_url.rstrip("/")
        self.timeout = timeout

    @property
    def provider_metadata(self) -> dict[str, Any]:
        return {
            **super().provider_metadata,
            "base_url": self.base_url,
            "configured": bool(self.api_key),
        }

    def generate_response(self, messages: list[Message], config: GenerationConfig) -> Message:
        if not self.api_key:
            raise ProviderError(
                "OpenAI-compatible provider is not configured. Set OPENAI_API_KEY "
                "or pass api_key explicitly."
            )
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [{"role": item.role, "content": item.content} for item in messages],
            "temperature": config.temperature,
            "max_tokens": config.max_tokens,
            "seed": config.seed,
        }
        if config.tools:
            payload["tools"] = config.tools
        try:
            response = httpx.post(
                f"{self.base_url}/chat/completions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            return Message(role="assistant", content=data["choices"][0]["message"]["content"])
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
            raise ProviderError(f"OpenAI-compatible request failed: {exc}") from exc
