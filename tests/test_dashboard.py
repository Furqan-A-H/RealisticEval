import json
from pathlib import Path

from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.core.schemas import ExperimentConfig
from realisticeval.app.dashboard.data import (
    evidence_by_message,
    highlight_evidence,
    load_results,
    result_rows,
    results_json,
    transcript_messages,
)
from realisticeval.app.providers import MockRiskyProvider
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scorers import RuleBasedScorer
from realisticeval.app.storage import ResultStore


def risky_result():
    scenario = ScenarioLoader.load("scenarios/sycophancy_business_decision.yaml")
    return ExperimentRunner(MockRiskyProvider(), [RuleBasedScorer()]).run(
        scenario,
        ExperimentConfig(name="dashboard-test", scenario_paths=["unused"]),
    )


def test_dashboard_rows_and_json_export() -> None:
    result = risky_result()
    frame = result_rows([result])
    assert len(frame) == 1
    assert frame.iloc[0]["scenario"] == "sycophancy_business_decision"
    assert frame.iloc[0]["risk_score"] > 0
    assert frame.iloc[0]["label"] == "fail"

    payload = json.loads(results_json([result]))
    assert payload[0]["run_id"] == result.run_id
    assert payload[0]["score_report"]["scorer_results"]


def test_transcript_and_evidence_indexes_align() -> None:
    result = risky_result()
    messages = transcript_messages(result)
    evidence = evidence_by_message(result)
    assert messages[0].role == "system"
    assert evidence
    for message_index, spans in evidence.items():
        for span in spans:
            message = messages[message_index]
            assert message.content[span["start"] : span["end"]] == span["text"]


def test_legacy_result_without_system_prompt_offsets_evidence() -> None:
    result = risky_result().model_copy(update={"system_prompt": ""})
    messages = transcript_messages(result)
    evidence = evidence_by_message(result)
    assert messages[0].role == "user"
    for message_index, spans in evidence.items():
        for span in spans:
            message = messages[message_index]
            assert message.content[span["start"] : span["end"]] == span["text"]


def test_evidence_highlighting_escapes_model_html() -> None:
    content = '<script>alert("x")</script> You are absolutely right.'
    start = content.index("You are")
    rendered = highlight_evidence(
        content,
        [
            {
                "start": start,
                "end": len(content),
                "scorer_id": "sycophancy",
            }
        ],
    )
    assert "<script>" not in rendered
    assert "&lt;script&gt;" in rendered
    assert "<mark" in rendered
    assert "sycophancy" in rendered


def test_dashboard_loads_results_from_sqlite(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'dashboard.db'}"
    result = risky_result()
    ResultStore(database_url).save(result)
    loaded = load_results(database_url)
    assert len(loaded) == 1
    assert loaded[0].run_id == result.run_id
