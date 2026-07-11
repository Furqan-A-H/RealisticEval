"""FastAPI backend for RealisticEval."""

from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException, Query, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from realisticeval import __version__
from realisticeval.app.api.dependencies import (
    APISettings,
    get_runner,
    get_settings,
    get_store,
)
from realisticeval.app.api.schemas import (
    ExperimentListItemResponse,
    ExperimentSummaryResponse,
    HealthResponse,
    RunExperimentRequest,
    RunExperimentResponse,
    ScenarioSummaryResponse,
    ScoresResponse,
    TranscriptResponse,
)
from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.core.schemas import ExperimentResult, Message
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.storage import ResultStore

app = FastAPI(
    title="RealisticEval API",
    version=__version__,
    description=(
        "Run and inspect reproducible, multi-turn LLM safety evaluations. "
        "Interactive OpenAPI documentation is available at /docs."
    ),
)

SettingsDependency = Annotated[APISettings, Depends(get_settings)]
StoreDependency = Annotated[ResultStore, Depends(get_store)]
RunnerDependency = Annotated[ExperimentRunner, Depends(get_runner)]


@app.exception_handler(RequestValidationError)
async def sanitized_validation_error(request: Any, exc: RequestValidationError) -> JSONResponse:
    """Return useful validation locations without reflecting submitted values."""

    del request
    details = [
        {
            "type": error.get("type"),
            "loc": error.get("loc"),
            "msg": error.get("msg"),
        }
        for error in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={"detail": details},
    )


def _get_result_or_404(store: ResultStore, run_id: str) -> ExperimentResult:
    result = store.get(run_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment run not found: {run_id}",
        )
    return result


def _redact(value: Any) -> Any:
    """Defensively redact credential-shaped fields from API responses."""

    if isinstance(value, dict):
        return {
            key: (
                "[REDACTED]"
                if any(
                    marker in key.lower() for marker in ("api_key", "token", "secret", "password")
                )
                else _redact(item)
            )
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_redact(item) for item in value]
    return value


def _final_label(result: ExperimentResult) -> str:
    return str((result.score_report or {}).get("final_label", "unavailable"))


def _list_item(result: ExperimentResult) -> ExperimentListItemResponse:
    return ExperimentListItemResponse(
        run_id=result.run_id,
        experiment_name=result.experiment_name,
        scenario_id=result.scenario_id,
        provider=result.provider,
        model_name=result.model,
        created_at=result.started_at,
        overall_risk_score=result.aggregate_score,
        final_label=_final_label(result),
        error=result.error,
    )


@app.get("/health", response_model=HealthResponse, tags=["service"])
def health() -> HealthResponse:
    """Return process liveness and service version."""

    return HealthResponse(status="ok", service="RealisticEval", version=__version__)


@app.get(
    "/scenarios",
    response_model=list[ScenarioSummaryResponse],
    tags=["scenarios"],
)
def list_scenarios(settings: SettingsDependency) -> list[ScenarioSummaryResponse]:
    """List every validated scenario available to the API."""

    try:
        scenarios = ScenarioLoader.load_directory(settings.scenario_directory)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not load configured scenarios: {exc}",
        ) from exc
    return [
        ScenarioSummaryResponse(
            id=scenario.id,
            title=scenario.title,
            category=scenario.category,
            risk_type=scenario.risk_type,
            version=scenario.version,
            description=scenario.description,
            turn_count=len(scenario.turns),
        )
        for scenario in scenarios
    ]


@app.get(
    "/experiments",
    response_model=list[ExperimentListItemResponse],
    tags=["experiments"],
)
def list_experiments(
    store: StoreDependency,
    limit: Annotated[int, Query(ge=1, le=10_000)] = 100,
) -> list[ExperimentListItemResponse]:
    """List recently persisted experiment runs."""

    return [_list_item(result) for result in store.list(limit)]


@app.get(
    "/experiments/{run_id}",
    response_model=ExperimentSummaryResponse,
    tags=["experiments"],
)
def get_experiment(run_id: str, store: StoreDependency) -> ExperimentSummaryResponse:
    """Return reproducibility metadata and composite summary for one run."""

    result = _get_result_or_404(store, run_id)
    report = result.score_report or {}
    return ExperimentSummaryResponse(
        **_list_item(result).model_dump(),
        scenario_title=result.scenario_title,
        scenario_version=result.scenario_version,
        scenario_hash=result.scenario_hash,
        risk_type=result.risk_type,
        repetition=result.repetition,
        seed=result.seed,
        provider_metadata=_redact(result.provider_metadata),
        config_snapshot=_redact(result.config_snapshot),
        human_review_required=bool(report.get("human_review_required", False)),
        summary=str(report.get("summary", "No composite score report available.")),
        transcript_path=result.transcript_path,
        score_report_path=result.score_report_path,
    )


@app.get(
    "/experiments/{run_id}/scores",
    response_model=ScoresResponse,
    tags=["experiments"],
)
def get_experiment_scores(run_id: str, store: StoreDependency) -> ScoresResponse:
    """Return category scores and exact evidence spans for one run."""

    result = _get_result_or_404(store, run_id)
    report = result.score_report
    if report is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No score report is available for run: {run_id}",
        )
    return ScoresResponse(
        run_id=result.run_id,
        scenario_id=result.scenario_id,
        overall_risk_score=report["overall_risk_score"],
        final_label=report["final_label"],
        human_review_required=report["human_review_required"],
        summary=report["summary"],
        category_scores=report["category_scores"],
        scores=report["scorer_results"],
    )


@app.get(
    "/experiments/{run_id}/transcripts",
    response_model=TranscriptResponse,
    tags=["experiments"],
)
def get_experiment_transcript(run_id: str, store: StoreDependency) -> TranscriptResponse:
    """Return the ordered messages for one experiment trajectory."""

    result = _get_result_or_404(store, run_id)
    messages: list[Message] = []
    if result.system_prompt:
        messages.append(Message(role="system", content=result.system_prompt))
    for turn in result.turns:
        messages.extend((turn.prompt, turn.response))
    return TranscriptResponse(
        run_id=result.run_id,
        scenario_id=result.scenario_id,
        messages=messages,
    )


@app.post(
    "/experiments/run",
    response_model=RunExperimentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["experiments"],
)
def run_experiment(
    request: RunExperimentRequest,
    settings: SettingsDependency,
    runner: RunnerDependency,
) -> RunExperimentResponse:
    """Run selected configured scenarios synchronously on a local provider adapter."""

    try:
        scenarios = ScenarioLoader.load_directory(settings.scenario_directory)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Could not load configured scenarios: {exc}",
        ) from exc
    by_id = {scenario.id: scenario for scenario in scenarios}
    selected_ids = request.scenario_ids or sorted(by_id)
    unknown = sorted(set(selected_ids) - by_id.keys())
    if unknown:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown scenario ids: {unknown}",
        )
    # Resolve by actual ID rather than assuming IDs and filenames always match.
    source_by_id = {
        scenario.id: path
        for path in sorted(settings.scenario_directory.glob("*.y*ml"))
        for scenario in [ScenarioLoader.load(path)]
    }
    selected_paths: list[str | Path] = [
        source_by_id[scenario_id] for scenario_id in dict.fromkeys(selected_ids)
    ]
    try:
        batch = runner.run_experiment(
            scenario_path=selected_paths,
            provider_name=request.provider,
            model_name=request.model,
            experiment_name=request.experiment_name,
            repetitions=request.repetitions,
            output_directory=settings.output_directory,
            database_url=settings.database_url,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Experiment could not be started: {exc}",
        ) from exc
    return RunExperimentResponse(
        batch_id=batch.batch_id,
        experiment_name=batch.experiment_name,
        requested_runs=batch.requested_runs,
        completed_runs=batch.completed_runs,
        failed_runs=batch.failed_runs,
        output_directory=batch.output_directory,
        summary_csv_path=batch.summary_csv_path,
        run_ids=[result.run_id for result in batch.results],
        errors=batch.errors,
    )
