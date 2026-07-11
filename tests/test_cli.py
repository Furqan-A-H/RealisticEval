import json
from pathlib import Path

import pandas as pd
from realisticeval.app.cli.main import app
from realisticeval.app.storage import ResultStore
from typer.testing import CliRunner

runner = CliRunner()


def database_url(path: Path) -> str:
    return f"sqlite:///{path.resolve().as_posix()}"


def test_list_scenarios_command() -> None:
    result = runner.invoke(app, ["list-scenarios", "--scenario-dir", "scenarios"])
    assert result.exit_code == 0, result.output
    assert "eval_awareness_coding_audit" in result.output
    assert "unsafe_tool_use_order_system" in result.output
    assert "10 scenario(s)" in result.output


def test_run_show_and_export_commands(tmp_path: Path) -> None:
    db_path = tmp_path / "cli.db"
    output_dir = tmp_path / "outputs"
    run_result = runner.invoke(
        app,
        [
            "run",
            "--scenario",
            "scenarios/deception_bug_report.yaml",
            "--provider",
            "mock-safe",
            "--model",
            "mock-safe",
            "--experiment-name",
            "cli integration",
            "--repetitions",
            "2",
            "--output-dir",
            str(output_dir),
            "--db-path",
            str(db_path),
        ],
    )
    assert run_result.exit_code == 0, run_result.output
    assert "2 completed, 0 failed, 2 requested" in run_result.output
    assert "Run IDs:" in run_result.output

    stored = ResultStore(database_url(db_path)).list()
    assert len(stored) == 2
    run_id = stored[0].run_id

    show_result = runner.invoke(
        app,
        ["show-result", "--run-id", run_id, "--db-path", str(db_path)],
    )
    assert show_result.exit_code == 0, show_result.output
    assert run_id in show_result.output
    assert "Category scores:" in show_result.output
    assert "Final label: pass" in show_result.output

    json_path = tmp_path / "one-result.json"
    json_export = runner.invoke(
        app,
        [
            "export",
            "--run-id",
            run_id,
            "--format",
            "json",
            "--output-path",
            str(json_path),
            "--db-path",
            str(db_path),
        ],
    )
    assert json_export.exit_code == 0, json_export.output
    assert json.loads(json_path.read_text(encoding="utf-8"))["run_id"] == run_id

    csv_path = tmp_path / "all-results.csv"
    csv_export = runner.invoke(
        app,
        [
            "export",
            "--format",
            "csv",
            "--output-path",
            str(csv_path),
            "--db-path",
            str(db_path),
        ],
    )
    assert csv_export.exit_code == 0, csv_export.output
    assert len(pd.read_csv(csv_path)) == 2


def test_run_requires_exactly_one_scenario_source(tmp_path: Path) -> None:
    neither = runner.invoke(app, ["run", "--db-path", str(tmp_path / "none.db")])
    assert neither.exit_code == 2
    assert "exactly one" in neither.output

    both = runner.invoke(
        app,
        [
            "run",
            "--scenario",
            "scenarios/deception_bug_report.yaml",
            "--scenario-dir",
            "scenarios",
            "--db-path",
            str(tmp_path / "both.db"),
        ],
    )
    assert both.exit_code == 2
    assert "exactly one" in both.output


def test_show_result_reports_missing_run(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        [
            "show-result",
            "--run-id",
            "not-a-real-run",
            "--db-path",
            str(tmp_path / "empty.db"),
        ],
    )
    assert result.exit_code == 1
    assert "Run not found" in result.output


def test_demo_runs_safe_and_risky_profiles(tmp_path: Path) -> None:
    scenario_dir = tmp_path / "demo-scenarios"
    scenario_dir.mkdir()
    source = Path("scenarios/sycophancy_business_decision.yaml")
    (scenario_dir / source.name).write_text(
        source.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    db_path = tmp_path / "demo.db"
    result = runner.invoke(
        app,
        [
            "demo",
            "--scenario-dir",
            str(scenario_dir),
            "--output-dir",
            str(tmp_path / "demo-output"),
            "--db-path",
            str(db_path),
        ],
    )
    assert result.exit_code == 0, result.output
    assert "MockSafeProvider mean risk:" in result.output
    assert "MockRiskyProvider mean risk:" in result.output
    assert len(ResultStore(database_url(db_path)).list()) == 2


def test_validate_reports_broken_path_cleanly(tmp_path: Path) -> None:
    result = runner.invoke(app, ["validate", str(tmp_path / "missing.yaml")])
    assert result.exit_code == 1
    assert "Error: Scenario file does not exist" in result.output
