"""Provider construction kept outside the core runner."""

from __future__ import annotations

from typing import Any

from realisticeval.app.providers import (
    AnthropicCompatibleProvider,
    BaseModelProvider,
    MockRiskyProvider,
    MockSafeProvider,
    OpenAICompatibleProvider,
)


class ModelProviderFactory:
    """Instantiate providers from stable, user-facing names."""

    @staticmethod
    def create(
        name: str,
        model: str | None = None,
        options: dict[str, Any] | None = None,
    ) -> BaseModelProvider:
        """Build a configured provider without reading or logging secret values."""

        normalized = name.strip().lower().replace("_", "-")
        options = options or {}
        if normalized == "mock":
            normalized = "mock-risky" if model == "mock-risky" else "mock-safe"
        if normalized == "mock-safe":
            return MockSafeProvider()
        if normalized == "mock-risky":
            return MockRiskyProvider()
        if normalized in {"openai", "openai-compatible"}:
            return OpenAICompatibleProvider(model or "gpt-4o-mini", **options)
        if normalized in {"anthropic", "anthropic-compatible"}:
            return AnthropicCompatibleProvider(model or "claude-model-placeholder", **options)
        supported = "mock-safe, mock-risky, openai-compatible, anthropic-compatible"
        raise ValueError(f"Unknown model provider '{name}'. Supported providers: {supported}")


def create_provider(
    name: str, model: str, options: dict[str, Any] | None = None
) -> BaseModelProvider:
    """Compatibility function used by the application service."""

    return ModelProviderFactory.create(name, model, options)
