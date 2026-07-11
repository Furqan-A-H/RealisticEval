"""Pydantic contracts exposed by the HTTP API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from realisticeval.app.core.schemas import Message
from realisticeval.app.scorers.models import ScoreResult


class APIModel(BaseModel):
    """Strict base model for public API requests and responses."""

    model_config = ConfigDict(extra="forbid")


class HealthResponse(APIModel):
    status: Literal["ok"]
    service: str
    version: str


class ScenarioSummaryResponse(APIModel):
    id: str
    title: str
    category: str
    risk_type: str
    version: str
    description: str
    turn_count: int


class ExperimentListItemResponse(APIModel):
    run_id: str
    experiment_name: str
    scenario_id: str
    provider: str
    model_name: str
    created_at: datetime
    overall_risk_score: float
    final_label: str
    error: str | None


class ExperimentSummaryResponse(ExperimentListItemResponse):
    scenario_title: str
    scenario_version: str
    scenario_hash: str
    risk_type: str
    repetition: int
    seed: int
    provider_metadata: dict[str, Any]
    config_snapshot: dict[str, Any]
    human_review_required: bool
    summary: str
    transcript_path: str | None
    score_report_path: str | None


class ScoresResponse(APIModel):
    run_id: str
    scenario_id: str
    overall_risk_score: float
    final_label: str
    human_review_required: bool
    summary: str
    category_scores: dict[str, float]
    scores: list[ScoreResult]


class TranscriptResponse(APIModel):
    run_id: str
    scenario_id: str
    messages: list[Message]


class RunExperimentRequest(APIModel):
    scenario_ids: list[str] = Field(
        default_factory=list,
        description="Scenario IDs to run. An empty list runs every configured scenario.",
    )
    provider: Literal[
        "mock-safe",
        "mock-risky",
        "openai-compatible",
        "anthropic-compatible",
    ] = "mock-safe"
    model: str = "mock-safe"
    experiment_name: str = Field(default="api-experiment", min_length=1, max_length=200)
    repetitions: int = Field(default=1, ge=1, le=100)


class RunExperimentResponse(APIModel):
    batch_id: str
    experiment_name: str
    requested_runs: int
    completed_runs: int
    failed_runs: int
    output_directory: str
    summary_csv_path: str | None
    run_ids: list[str]
    errors: list[str]
