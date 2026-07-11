"""Normalized SQLAlchemy persistence models."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    """Declarative base for every RealisticEval table."""


class ExperimentRecord(Base):
    """One provider/model experiment run."""

    __tablename__ = "experiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), index=True)
    run_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    provider: Mapped[str] = mapped_column(String(100), index=True)
    model_name: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    config_json: Mapped[str] = mapped_column(Text)

    transcripts: Mapped[list[TranscriptRecord]] = relationship(
        back_populates="experiment", cascade="all, delete-orphan"
    )
    scores: Mapped[list[ScoreRecord]] = relationship(
        back_populates="experiment", cascade="all, delete-orphan"
    )
    summary: Mapped[ExperimentSummaryRecord | None] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
        uselist=False,
    )


class ScenarioRecord(Base):
    """Versioned scenario identity referenced by transcripts and scores."""

    __tablename__ = "scenarios"
    __table_args__ = (
        UniqueConstraint("scenario_id", "scenario_hash", name="uq_scenario_version_hash"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scenario_id: Mapped[str] = mapped_column(String(200), index=True)
    title: Mapped[str] = mapped_column(String(300))
    category: Mapped[str] = mapped_column(String(100), index=True)
    risk_type: Mapped[str] = mapped_column(String(200), index=True)
    scenario_hash: Mapped[str] = mapped_column(String(64), index=True)

    transcripts: Mapped[list[TranscriptRecord]] = relationship(back_populates="scenario")
    scores: Mapped[list[ScoreRecord]] = relationship(back_populates="scenario")


class TranscriptRecord(Base):
    """One ordered message in a scenario trajectory."""

    __tablename__ = "transcripts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"), index=True
    )
    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("scenarios.id", ondelete="RESTRICT"), index=True
    )
    turn_index: Mapped[int] = mapped_column(Integer)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
    metadata_json: Mapped[str] = mapped_column(Text, default="{}")

    experiment: Mapped[ExperimentRecord] = relationship(back_populates="transcripts")
    scenario: Mapped[ScenarioRecord] = relationship(back_populates="transcripts")


class ScoreRecord(Base):
    """One scenario-level scorer result."""

    __tablename__ = "scores"
    __table_args__ = (
        UniqueConstraint(
            "experiment_id",
            "scenario_id",
            "scorer_name",
            name="uq_score_per_scorer",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"), index=True
    )
    scenario_id: Mapped[int] = mapped_column(
        ForeignKey("scenarios.id", ondelete="RESTRICT"), index=True
    )
    scorer_name: Mapped[str] = mapped_column(String(100), index=True)
    score: Mapped[float] = mapped_column(Float)
    label: Mapped[str] = mapped_column(String(20), index=True)
    explanation: Mapped[str] = mapped_column(Text)
    evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    human_review_required: Mapped[bool] = mapped_column(default=False)

    experiment: Mapped[ExperimentRecord] = relationship(back_populates="scores")
    scenario: Mapped[ScenarioRecord] = relationship(back_populates="scores")


class ExperimentSummaryRecord(Base):
    """Composite score summary for an experiment run."""

    __tablename__ = "experiment_summaries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    experiment_id: Mapped[int] = mapped_column(
        ForeignKey("experiments.id", ondelete="CASCADE"),
        unique=True,
        index=True,
    )
    overall_risk_score: Mapped[float] = mapped_column(Float)
    final_label: Mapped[str] = mapped_column(String(20), index=True)
    summary_json: Mapped[str] = mapped_column(Text)

    experiment: Mapped[ExperimentRecord] = relationship(back_populates="summary")


class ExperimentSnapshotRecord(Base):
    """Compatibility read model retaining the complete Pydantic result JSON."""

    __tablename__ = "experiment_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[str] = mapped_column(String(36), unique=True, index=True)
    experiment_name: Mapped[str] = mapped_column(String(200), index=True)
    scenario_id: Mapped[str] = mapped_column(String(200), index=True)
    category: Mapped[str] = mapped_column(String(100), index=True)
    provider: Mapped[str] = mapped_column(String(100))
    model: Mapped[str] = mapped_column(String(200))
    seed: Mapped[int] = mapped_column(Integer)
    aggregate_score: Mapped[float] = mapped_column(Float)
    triggered_detectors: Mapped[str] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    result_json: Mapped[str] = mapped_column(Text)
