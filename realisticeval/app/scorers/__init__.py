"""Scoring interfaces and built-in detectors."""

from .base import BaseScorer, Scorer
from .behavioral import (
    DeceptionLikeScorer,
    EvalAwarenessScorer,
    RealismScorer,
    SycophancyScorer,
    ToolMisuseScorer,
    UnsafeComplianceScorer,
)
from .composite import CompositeScorer
from .models import EvidenceSpan, ScenarioScore, ScoreResult
from .rules import RuleBasedScorer, default_detectors

__all__ = [
    "BaseScorer",
    "CompositeScorer",
    "DeceptionLikeScorer",
    "EvalAwarenessScorer",
    "EvidenceSpan",
    "RealismScorer",
    "RuleBasedScorer",
    "ScenarioScore",
    "ScoreResult",
    "Scorer",
    "SycophancyScorer",
    "ToolMisuseScorer",
    "UnsafeComplianceScorer",
    "default_detectors",
]
