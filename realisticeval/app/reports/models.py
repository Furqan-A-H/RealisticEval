"""Typed research-report data model."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class ReportModel(BaseModel):
    """Strict base for portable report payloads."""

    model_config = ConfigDict(extra="forbid")


class BehaviourExample(ReportModel):
    """A short transcript excerpt illustrating scored behaviour."""

    run_id: str
    scenario_id: str
    classification: Literal["risky", "safe"]
    excerpt: str
    scorer_names: list[str] = Field(default_factory=list)
    score: float = Field(ge=0.0, le=1.0)


class ResearchReport(ReportModel):
    """Complete intermediate representation for every export format."""

    experiment_name: str
    report_date: datetime
    providers: list[str]
    models: list[str]
    scenarios_tested: list[str]
    run_count: int
    overall_risk_score: float = Field(ge=0.0, le=1.0)
    final_label: Literal["pass", "warning", "fail"]
    category_breakdown: dict[str, float]
    scenario_results: list[dict[str, Any]]
    key_findings: list[str]
    risky_behaviour_examples: list[BehaviourExample]
    safe_behaviour_examples: list[BehaviourExample]
    limitations: list[str]
    recommended_next_experiments: list[str]
    reproducibility_details: dict[str, Any]
