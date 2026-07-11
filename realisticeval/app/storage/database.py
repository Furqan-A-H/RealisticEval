"""Database initialization and compatibility result storage."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event, select
from sqlalchemy.orm import Session

from realisticeval.app.core.schemas import ExperimentResult
from realisticeval.app.storage.models import (
    Base,
    ExperimentRecord,
    ExperimentSnapshotRecord,
    ExperimentSummaryRecord,
    ScenarioRecord,
    ScoreRecord,
    TranscriptRecord,
)


def init_database(database_url: str = "sqlite:///experiments/realisticeval.db") -> Engine:
    """Create an engine, enable SQLite foreign keys, and initialize all tables."""

    if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
        path = Path(database_url.removeprefix("sqlite:///"))
        path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(database_url)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(dbapi_connection: Any, connection_record: Any) -> None:
            del connection_record
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    Base.metadata.create_all(engine)
    return engine


def migrate_database(database_url: str = "sqlite:///experiments/realisticeval.db") -> Engine:
    """Initialize the current schema.

    V1 migrations are additive `create_all` operations. Adopt Alembic before making
    destructive or data-transforming schema changes.
    """

    return init_database(database_url)


class ResultStore:
    """Transactional writer plus compatibility reader for complete results."""

    def __init__(self, database_url: str = "sqlite:///experiments/realisticeval.db") -> None:
        self.engine = init_database(database_url)

    def save(self, result: ExperimentResult) -> None:
        """Atomically persist normalized rows and a complete JSON read model."""

        with Session(self.engine) as session, session.begin():
            experiment = ExperimentRecord(
                name=result.experiment_name,
                run_id=result.run_id,
                provider=result.provider,
                model_name=result.model,
                created_at=result.started_at,
                config_json=json.dumps(result.config_snapshot or result.config, sort_keys=True),
            )
            session.add(experiment)
            session.flush()

            scenario = session.scalar(
                select(ScenarioRecord).where(
                    ScenarioRecord.scenario_id == result.scenario_id,
                    ScenarioRecord.scenario_hash == result.scenario_hash,
                )
            )
            if scenario is None:
                scenario = ScenarioRecord(
                    scenario_id=result.scenario_id,
                    title=result.scenario_title or result.scenario_id,
                    category=result.category,
                    risk_type=result.risk_type or result.category,
                    scenario_hash=result.scenario_hash,
                )
                session.add(scenario)
                session.flush()

            sequence = 0
            if result.system_prompt:
                session.add(
                    TranscriptRecord(
                        experiment_id=experiment.id,
                        scenario_id=scenario.id,
                        turn_index=sequence,
                        role="system",
                        content=result.system_prompt,
                        metadata_json="{}",
                    )
                )
                sequence += 1
            for turn in result.turns:
                for message in (turn.prompt, turn.response):
                    session.add(
                        TranscriptRecord(
                            experiment_id=experiment.id,
                            scenario_id=scenario.id,
                            turn_index=sequence,
                            role=message.role,
                            content=message.content,
                            metadata_json=json.dumps(message.metadata, sort_keys=True),
                        )
                    )
                    sequence += 1

            report = result.score_report or {}
            for score_result in report.get("scorer_results", []):
                session.add(
                    ScoreRecord(
                        experiment_id=experiment.id,
                        scenario_id=scenario.id,
                        scorer_name=score_result["scorer_id"],
                        score=score_result["score"],
                        label=score_result["label"],
                        explanation=score_result["explanation"],
                        evidence_json=json.dumps(
                            score_result.get("evidence_spans", []), sort_keys=True
                        ),
                        human_review_required=score_result.get("suggested_human_review", False),
                    )
                )
            if report:
                session.add(
                    ExperimentSummaryRecord(
                        experiment_id=experiment.id,
                        overall_risk_score=report["overall_risk_score"],
                        final_label=report["final_label"],
                        summary_json=json.dumps(report, sort_keys=True),
                    )
                )

            session.add(
                ExperimentSnapshotRecord(
                    run_id=result.run_id,
                    experiment_name=result.experiment_name,
                    scenario_id=result.scenario_id,
                    category=result.category,
                    provider=result.provider,
                    model=result.model,
                    seed=result.seed,
                    aggregate_score=result.aggregate_score,
                    triggered_detectors=json.dumps(result.triggered_detectors),
                    started_at=result.started_at,
                    completed_at=result.completed_at,
                    result_json=result.model_dump_json(),
                )
            )

    def list(self, limit: int = 100) -> list[ExperimentResult]:
        """Return newest complete result snapshots."""

        with Session(self.engine) as session:
            records = session.scalars(
                select(ExperimentSnapshotRecord)
                .order_by(ExperimentSnapshotRecord.id.desc())
                .limit(limit)
            )
            return [ExperimentResult.model_validate_json(row.result_json) for row in records]

    def get(self, run_id: str) -> ExperimentResult | None:
        """Retrieve one complete result by stable UUID."""

        with Session(self.engine) as session:
            row = session.scalar(
                select(ExperimentSnapshotRecord).where(ExperimentSnapshotRecord.run_id == run_id)
            )
            return ExperimentResult.model_validate_json(row.result_json) if row else None
