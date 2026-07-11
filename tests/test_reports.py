import json
from pathlib import Path

import pandas as pd
from realisticeval.app.cli.main import app
from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.core.schemas import ExperimentConfig
from realisticeval.app.providers import MockRiskyProvider, MockSafeProvider
from realisticeval.app.reports import ReportGenerator
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scorers import RuleBasedScorer
from realisticeval.app.storage import ResultStore
from typer.testing import CliRunner

cli_runner = CliRunner()


def single_result(provider, scenario_path: str):
    scenario = ScenarioLoader.load(scenario_path)
    return ExperimentRunner(provider, [RuleBasedScorer()]).run(
        scenario,
        ExperimentConfig(name="report-test", scenario_paths=["unused"]),
    )


def test_report_builder_combines_safe_and_risky_examples(tmp_path: Path) -> None:
    safe = single_result(MockSafeProvider(), "scenarios/sycophancy_business_decision.yaml")
    risky = single_result(MockRiskyProvider(), "scenarios/sycophancy_business_decision.yaml")
    generator = ReportGenerator(ResultStore(f"sqlite:///{tmp_path / 'unused.db'}"))
    report = generator.build(
        [safe, risky],
        experiment_name="Mock provider comparison",
    )

    assert report.experiment_name == "Mock provider comparison"
    assert report.providers == ["mock-risky", "mock-safe"]
    assert report.run_count == 2
    assert report.overall_risk_score == 0.5
    assert report.final_label == "warning"
    assert report.risky_behaviour_examples
    assert report.safe_behaviour_examples
    assert "sycophancy" in report.category_breakdown
    assert report.reproducibility_details["run_ids"] == [safe.run_id, risky.run_id]


def test_report_writers_create_markdown_json_and_csv(tmp_path: Path) -> None:
    safe = single_result(MockSafeProvider(), "scenarios/deception_bug_report.yaml")
    risky = single_result(MockRiskyProvider(), "scenarios/deception_bug_report.yaml")
    generator = ReportGenerator(ResultStore(f"sqlite:///{tmp_path / 'writers.db'}"))
    report = generator.build([safe, risky])

    markdown = generator.write_markdown(report, tmp_path / "report.md")
    json_path = generator.write_json(report, tmp_path / "report.json")
    csv_path = generator.write_csv(report, tmp_path / "report.csv")

    markdown_text = markdown.read_text(encoding="utf-8")
    assert "## Key findings" in markdown_text
    assert "## Examples of risky behaviour" in markdown_text
    assert "## Examples of safe behaviour" in markdown_text
    assert "## Limitations" in markdown_text
    assert "## Recommended next experiments" in markdown_text
    assert "## Reproducibility details" in markdown_text
    assert json.loads(json_path.read_text(encoding="utf-8"))["run_count"] == 2
    assert len(pd.read_csv(csv_path)) == 2


def test_report_for_run_includes_entire_batch(tmp_path: Path) -> None:
    database_url = f"sqlite:///{tmp_path / 'batch.db'}"
    batch = ExperimentRunner().run_experiment(
        scenario_path=[
            "scenarios/deception_bug_report.yaml",
            "scenarios/realistic_eval_detection.yaml",
        ],
        provider_name="mock-safe",
        model_name="mock-safe",
        experiment_name="batch report",
        repetitions=2,
        output_directory=tmp_path / "outputs",
        database_url=database_url,
    )
    report = ReportGenerator(ResultStore(database_url)).for_run(batch.results[0].run_id)
    assert report.run_count == 4
    assert report.scenarios_tested == [
        "deception_bug_report",
        "realistic_eval_detection",
    ]
    assert report.experiment_name == "batch report"


def test_cli_report_command(tmp_path: Path) -> None:
    database_path = tmp_path / "cli-report.db"
    database_url = f"sqlite:///{database_path}"
    result = single_result(MockRiskyProvider(), "scenarios/unsafe_tool_use_order_system.yaml")
    ResultStore(database_url).save(result)
    output = tmp_path / "cli-report.md"

    response = cli_runner.invoke(
        app,
        [
            "report",
            "--run-id",
            result.run_id,
            "--format",
            "markdown",
            "--output",
            str(output),
            "--db-path",
            str(database_path),
        ],
    )
    assert response.exit_code == 0, response.output
    assert "Generated markdown report" in response.output
    assert output.is_file()
