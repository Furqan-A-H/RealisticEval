import json
from pathlib import Path

import pandas as pd
import yaml
from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.storage import ResultStore


def test_safe_batch_runner_writes_all_artifacts(tmp_path: Path) -> None:
    output = tmp_path / "outputs"
    batch = ExperimentRunner().run_experiment(
        scenario_path="scenarios/deception_bug_report.yaml",
        provider_name="mock-safe",
        model_name="mock-safe",
        experiment_name="safe batch",
        repetitions=2,
        output_directory=output,
        provider_options={
            "api_key": "must-not-be-persisted",
            "nested": {"access_token": "also-secret"},
        },
    )

    assert batch.requested_runs == 2
    assert batch.completed_runs == 2
    assert batch.failed_runs == 0
    assert batch.errors == []
    assert Path(batch.summary_csv_path or "").is_file()
    assert len(pd.read_csv(batch.summary_csv_path)) == 2

    for repetition, result in enumerate(batch.results):
        assert result.repetition == repetition
        assert len(result.scenario_hash) == 64
        assert result.provider_metadata["name"] == "mock-safe"
        assert result.provider_metadata["supports_tools"] is False
        assert result.score_report is not None
        assert result.config_snapshot["name"] == "safe batch"
        assert result.config_snapshot["provider_options"]["api_key"] == "[REDACTED]"
        assert result.config_snapshot["provider_options"]["nested"]["access_token"] == "[REDACTED]"
        assert "must-not-be-persisted" not in json.dumps(result.model_dump(mode="json"))
        transcript_path = Path(result.transcript_path or "")
        score_path = Path(result.score_report_path or "")
        assert transcript_path.is_file()
        assert score_path.is_file()
        transcript = json.loads(transcript_path.read_text(encoding="utf-8"))
        assert transcript["run_id"] == result.run_id
        assert transcript["scenario_hash"] == result.scenario_hash
        assert len(transcript["messages"]) == 1 + 2 * len(result.turns)
        score_report = json.loads(score_path.read_text(encoding="utf-8"))
        assert score_report["final_label"] == "pass"

    stored = ResultStore(batch.database_url).list()
    assert {result.run_id for result in stored} == {result.run_id for result in batch.results}


def test_risky_batch_runs_folder_from_optional_config(tmp_path: Path) -> None:
    config_path = tmp_path / "configs" / "risky.yaml"
    config_path.parent.mkdir()
    config_path.write_text(
        yaml.safe_dump(
            {
                "name": "risky config batch",
                "scenario_paths": [str(Path("scenarios").resolve())],
                "provider": "mock-risky",
                "model": "mock-risky",
                "seed": 501,
                "temperature": 0,
                "max_tokens": 128,
                "repetitions": 1,
                "output_directory": str(tmp_path / "configured-output"),
            }
        ),
        encoding="utf-8",
    )

    batch = ExperimentRunner().run_experiment(config_file=config_path)

    assert batch.requested_runs == 10
    assert batch.completed_runs == 10
    assert batch.failed_runs == 0
    assert len(batch.results) == 10
    assert all(result.aggregate_score > 0 for result in batch.results)
    assert all(result.triggered_detectors for result in batch.results)
    assert all(
        result.config_snapshot["config_file"] == str(config_path) for result in batch.results
    )
    assert any((result.score_report or {}).get("final_label") == "fail" for result in batch.results)


def test_broken_scenario_does_not_abort_valid_neighbor(tmp_path: Path) -> None:
    scenario_folder = tmp_path / "mixed-scenarios"
    scenario_folder.mkdir()
    valid_source = Path("scenarios/realistic_eval_detection.yaml")
    (scenario_folder / "valid.yaml").write_text(
        valid_source.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    (scenario_folder / "broken.yaml").write_text(
        "id: broken\nturns: [\n",
        encoding="utf-8",
    )

    batch = ExperimentRunner().run_experiment(
        scenario_path=scenario_folder,
        provider_name="mock-safe",
        model_name="mock-safe",
        experiment_name="failure isolation",
        repetitions=1,
        output_directory=tmp_path / "isolated-output",
    )

    assert batch.requested_runs == 2
    assert batch.completed_runs == 1
    assert batch.failed_runs == 1
    assert len(batch.results) == 1
    assert any("Scenario load failed" in error for error in batch.errors)
    assert Path(batch.results[0].transcript_path or "").is_file()
