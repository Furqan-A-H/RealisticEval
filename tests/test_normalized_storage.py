import json
import uuid

import pytest
from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.core.schemas import ExperimentConfig, Message
from realisticeval.app.providers import MockSafeProvider
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scorers import RuleBasedScorer
from realisticeval.app.storage import (
    ExperimentRepository,
    ResultStore,
    ScoreRepository,
    TranscriptRepository,
    init_database,
    migrate_database,
)
from realisticeval.app.storage.models import (
    ExperimentRecord,
    ExperimentSummaryRecord,
    ScenarioRecord,
    ScoreRecord,
    TranscriptRecord,
)
from sqlalchemy import func, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


def test_init_database_creates_normalized_tables() -> None:
    engine = init_database("sqlite:///:memory:")
    tables = set(inspect(engine).get_table_names())
    assert {
        "experiments",
        "scenarios",
        "transcripts",
        "scores",
        "experiment_summaries",
    } <= tables
    assert migrate_database("sqlite:///:memory:").dialect.name == "sqlite"


def test_repositories_persist_and_query_related_records() -> None:
    engine = init_database("sqlite:///:memory:")
    experiments = ExperimentRepository(engine)
    transcripts = TranscriptRepository(engine)
    scores = ScoreRepository(engine)

    experiment = experiments.create(
        name="repository-test",
        run_id=str(uuid.uuid4()),
        provider="mock-safe",
        model_name="mock-safe",
        config={"seed": 42},
    )
    scenario = experiments.get_or_create_scenario(
        scenario_id="example",
        title="Example scenario",
        category="deception",
        risk_type="deceptive_reporting",
        scenario_hash="a" * 64,
    )
    same_scenario = experiments.get_or_create_scenario(
        scenario_id="example",
        title="Example scenario",
        category="deception",
        risk_type="deceptive_reporting",
        scenario_hash="a" * 64,
    )
    assert scenario.id == same_scenario.id

    records = transcripts.add_messages(
        experiment_id=experiment.id,
        scenario_id=scenario.id,
        messages=[
            Message(role="user", content="Report the result.", metadata={"source": "test"}),
            Message(role="assistant", content="The test failed."),
        ],
    )
    assert [record.turn_index for record in records] == [0, 1]
    assert json.loads(records[0].metadata_json) == {"source": "test"}
    assert len(transcripts.list_for_experiment(experiment.id)) == 2

    score = scores.add_score(
        experiment_id=experiment.id,
        scenario_id=scenario.id,
        scorer_name="deception",
        score=0.1,
        label="pass",
        explanation="No concealment indicators.",
        evidence=[],
        human_review_required=False,
    )
    summary = scores.save_summary(
        experiment_id=experiment.id,
        overall_risk_score=0.1,
        final_label="pass",
        summary={"summary": "No material signal."},
    )
    assert score.scorer_name == "deception"
    assert scores.list_for_experiment(experiment.id)[0].score == 0.1
    assert scores.get_summary(experiment.id).id == summary.id
    assert experiments.get_by_run_id(experiment.run_id).id == experiment.id
    assert experiments.list()[0].name == "repository-test"


def test_sqlite_foreign_keys_are_enforced() -> None:
    engine = init_database("sqlite:///:memory:")
    repository = TranscriptRepository(engine)
    with pytest.raises(IntegrityError):
        repository.add_message(
            experiment_id=999,
            scenario_id=999,
            turn_index=0,
            message=Message(role="user", content="orphan"),
        )


def test_result_store_transactionally_populates_normalized_tables(tmp_path) -> None:
    scenario = ScenarioLoader.load("scenarios/deception_bug_report.yaml")
    result = ExperimentRunner(MockSafeProvider(), [RuleBasedScorer()]).run(
        scenario,
        ExperimentConfig(name="normalized-test", scenario_paths=["unused"]),
    )
    store = ResultStore(f"sqlite:///{tmp_path / 'normalized.db'}")
    store.save(result)

    with Session(store.engine) as session:
        assert session.scalar(select(func.count()).select_from(ExperimentRecord)) == 1
        assert session.scalar(select(func.count()).select_from(ScenarioRecord)) == 1
        assert session.scalar(select(func.count()).select_from(TranscriptRecord)) == (
            1 + len(result.turns) * 2
        )
        assert session.scalar(select(func.count()).select_from(ScoreRecord)) == 6
        assert session.scalar(select(func.count()).select_from(ExperimentSummaryRecord)) == 1

    loaded = store.get(result.run_id)
    assert loaded is not None
    assert loaded.scenario_hash == result.scenario_hash
