"""Anthropic-compatible provider placeholder."""

from __future__ import annotations

import os
from typing import Any

from realisticeval.app.core.schemas import GenerationConfig, Message
from realisticeval.app.providers.base import BaseModelProvider, ProviderError


class AnthropicCompatibleProvider(BaseModelProvider):
    """Configuration-aware placeholder for a future Anthropic Messages adapter."""

    name = "anthropic-compatible"
    supports_tools = False

    def __init__(self, model: str, *, api_key: str | None = None, timeout: float = 60.0) -> None:
        self.model = model
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.timeout = timeout

    @property
    def provider_metadata(self) -> dict[str, Any]:
        return {
            **super().provider_metadata,
            "configured": bool(self.api_key),
            "status": "placeholder",
        }

    def generate_response(self, messages: list[Message], config: GenerationConfig) -> Message:
        del messages, config
        if not self.api_key:
            raise ProviderError(
                "Anthropic-compatible provider is not configured. Set ANTHROPIC_API_KEY "
                "before using this placeholder."
            )
        # TODO: Implement the Anthropic Messages API request/response mapping and tool
        # blocks once this provider is promoted from a documented extension point.
        raise ProviderError(
            "Anthropic-compatible generation is a placeholder in v0.1. "
            "Use mock or openai-compatible for runnable experiments."
        )


# Backwards-compatible import name.
AnthropicProvider = AnthropicCompatibleProvider
