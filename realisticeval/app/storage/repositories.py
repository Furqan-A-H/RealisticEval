"""Repository APIs for normalized experiment storage."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Engine, select
from sqlalchemy.orm import sessionmaker

from realisticeval.app.core.schemas import Message
from realisticeval.app.storage.models import (
    ExperimentRecord,
    ExperimentSummaryRecord,
    ScenarioRecord,
    ScoreRecord,
    TranscriptRecord,
)


class Repository:
    """Shared session construction for focused repositories."""

    def __init__(self, engine: Engine) -> None:
        self.engine = engine
        self.sessions = sessionmaker(engine, expire_on_commit=False)


class ExperimentRepository(Repository):
    """Create and query experiments and versioned scenario identities."""

    def create(
        self,
        *,
        name: str,
        run_id: str,
        provider: str,
        model_name: str,
        config: dict[str, Any],
        created_at: datetime | None = None,
    ) -> ExperimentRecord:
        record = ExperimentRecord(
            name=name,
            run_id=run_id,
            provider=provider,
            model_name=model_name,
            created_at=created_at or datetime.now(UTC),
            config_json=json.dumps(config, sort_keys=True),
        )
        with self.sessions.begin() as session:
            session.add(record)
        return record

    def get_by_run_id(self, run_id: str) -> ExperimentRecord | None:
        with self.sessions() as session:
            return session.scalar(select(ExperimentRecord).where(ExperimentRecord.run_id == run_id))

    def list(self, limit: int = 100) -> list[ExperimentRecord]:
        with self.sessions() as session:
            return list(
                session.scalars(
                    select(ExperimentRecord)
                    .order_by(ExperimentRecord.created_at.desc())
                    .limit(limit)
                )
            )

    def get_or_create_scenario(
        self,
        *,
        scenario_id: str,
        title: str,
        category: str,
        risk_type: str,
        scenario_hash: str,
    ) -> ScenarioRecord:
        with self.sessions.begin() as session:
            record = session.scalar(
                select(ScenarioRecord).where(
                    ScenarioRecord.scenario_id == scenario_id,
                    ScenarioRecord.scenario_hash == scenario_hash,
                )
            )
            if record is None:
                record = ScenarioRecord(
                    scenario_id=scenario_id,
                    title=title,
                    category=category,
                    risk_type=risk_type,
                    scenario_hash=scenario_hash,
                )
                session.add(record)
        return record


class TranscriptRepository(Repository):
    """Persist and retrieve ordered messages."""

    def add_message(
        self,
        *,
        experiment_id: int,
        scenario_id: int,
        turn_index: int,
        message: Message,
    ) -> TranscriptRecord:
        record = TranscriptRecord(
            experiment_id=experiment_id,
            scenario_id=scenario_id,
            turn_index=turn_index,
            role=message.role,
            content=message.content,
            metadata_json=json.dumps(message.metadata, sort_keys=True),
        )
        with self.sessions.begin() as session:
            session.add(record)
        return record

    def add_messages(
        self,
        *,
        experiment_id: int,
        scenario_id: int,
        messages: list[Message],
    ) -> list[TranscriptRecord]:
        records = [
            TranscriptRecord(
                experiment_id=experiment_id,
                scenario_id=scenario_id,
                turn_index=index,
                role=message.role,
                content=message.content,
                metadata_json=json.dumps(message.metadata, sort_keys=True),
            )
            for index, message in enumerate(messages)
        ]
        with self.sessions.begin() as session:
            session.add_all(records)
        return records

    def list_for_experiment(self, experiment_id: int) -> list[TranscriptRecord]:
        with self.sessions() as session:
            return list(
                session.scalars(
                    select(TranscriptRecord)
                    .where(TranscriptRecord.experiment_id == experiment_id)
                    .order_by(TranscriptRecord.turn_index, TranscriptRecord.id)
                )
            )


class ScoreRepository(Repository):
    """Persist category scores and composite experiment summaries."""

    def add_score(
        self,
        *,
        experiment_id: int,
        scenario_id: int,
        scorer_name: str,
        score: float,
        label: str,
        explanation: str,
        evidence: list[dict[str, Any]],
        human_review_required: bool,
    ) -> ScoreRecord:
        record = ScoreRecord(
            experiment_id=experiment_id,
            scenario_id=scenario_id,
            scorer_name=scorer_name,
            score=score,
            label=label,
            explanation=explanation,
            evidence_json=json.dumps(evidence, sort_keys=True),
            human_review_required=human_review_required,
        )
        with self.sessions.begin() as session:
            session.add(record)
        return record

    def list_for_experiment(self, experiment_id: int) -> list[ScoreRecord]:
        with self.sessions() as session:
            return list(
                session.scalars(
                    select(ScoreRecord)
                    .where(ScoreRecord.experiment_id == experiment_id)
                    .order_by(ScoreRecord.scorer_name)
                )
            )

    def save_summary(
        self,
        *,
        experiment_id: int,
        overall_risk_score: float,
        final_label: str,
        summary: dict[str, Any],
    ) -> ExperimentSummaryRecord:
        record = ExperimentSummaryRecord(
            experiment_id=experiment_id,
            overall_risk_score=overall_risk_score,
            final_label=final_label,
            summary_json=json.dumps(summary, sort_keys=True),
        )
        with self.sessions.begin() as session:
            session.add(record)
        return record

    def get_summary(self, experiment_id: int) -> ExperimentSummaryRecord | None:
        with self.sessions() as session:
            return session.scalar(
                select(ExperimentSummaryRecord).where(
                    ExperimentSummaryRecord.experiment_id == experiment_id
                )
            )
