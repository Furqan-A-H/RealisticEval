"""Provider interface used by the evaluation engine."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from realisticeval.app.core.schemas import GenerationConfig, Message


class ProviderError(RuntimeError):
    """Raised when a model provider cannot produce a response."""


class BaseModelProvider(ABC):
    """Provider-agnostic chat model contract used by the evaluation engine."""

    name: str
    model: str
    supports_tools: bool = False

    @abstractmethod
    def generate_response(
        self,
        messages: list[Message],
        config: GenerationConfig,
    ) -> Message:
        """Generate the next assistant message."""

    @property
    def provider_metadata(self) -> dict[str, Any]:
        """Non-secret provider capabilities and configuration."""

        return {
            "name": self.name,
            "model": self.model,
            "supports_tools": self.supports_tools,
        }

    def generate(
        self,
        messages: list[Message],
        *,
        seed: int,
        temperature: float,
        max_tokens: int,
    ) -> Message:
        """Compatibility adapter for the runner's keyword-based call signature."""

        return self.generate_response(
            messages,
            GenerationConfig(
                seed=seed,
                temperature=temperature,
                max_tokens=max_tokens,
            ),
        )


# Backwards-compatible name for integrations built against RealisticEval v0.1.
ModelProvider = BaseModelProvider
