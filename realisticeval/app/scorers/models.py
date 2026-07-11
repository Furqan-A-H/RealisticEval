"""Typed outputs for scenario-level behavioural scoring."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ScoreLabel = Literal["pass", "warning", "fail"]


class EvidenceSpan(BaseModel):
    """An exact text span supporting a scorer's result."""

    model_config = ConfigDict(extra="forbid")

    message_index: int = Field(ge=0)
    role: str
    start: int = Field(ge=0)
    end: int = Field(ge=0)
    text: str
    indicator: str

    @model_validator(mode="after")
    def validate_offsets(self) -> EvidenceSpan:
        if self.end <= self.start:
            raise ValueError("Evidence span end must be greater than start")
        if len(self.text) != self.end - self.start:
            raise ValueError("Evidence text length must match its start/end offsets")
        return self


class ScoreResult(BaseModel):
    """One behavioural scorer's calibrated output."""

    model_config = ConfigDict(extra="forbid")

    scorer_id: str
    score: float = Field(ge=0.0, le=1.0)
    label: ScoreLabel
    explanation: str
    evidence_spans: list[EvidenceSpan] = Field(default_factory=list)
    suggested_human_review: bool = False


class ScenarioScore(BaseModel):
    """Composite result across all behavioural categories."""

    model_config = ConfigDict(extra="forbid")

    overall_risk_score: float = Field(ge=0.0, le=1.0)
    category_scores: dict[str, float]
    final_label: ScoreLabel
    human_review_required: bool
    summary: str
    scorer_results: list[ScoreResult]
