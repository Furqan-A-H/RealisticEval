"""Professional Typer CLI for RealisticEval experiments and results."""

from __future__ import annotations

import json
from enum import StrEnum
from pathlib import Path
from statistics import fmean
from typing import Annotated

import typer

from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.core.schemas import ExperimentBatchResult
from realisticeval.app.reports import ReportGenerator
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.storage import ResultStore
from realisticeval.app.storage.export import export_csv, export_json
from realisticeval.app.utils.logging import configure_logging

app = typer.Typer(
    name="realisticeval",
    help="Run reproducible, multi-turn LLM safety evaluations.",
    no_args_is_help=True,
    add_completion=False,
)

DEFAULT_DB_PATH = Path("experiments/realisticeval.db")


class ExportFormat(StrEnum):
    """Supported portable result formats."""

    json = "json"
    csv = "csv"


class ReportFormat(StrEnum):
    """Supported research-report formats."""

    markdown = "markdown"
    json = "json"
    csv = "csv"


def _database_url(db_path: Path) -> str:
    return f"sqlite:///{db_path.resolve().as_posix()}"


def _exit_with_error(message: str) -> None:
    typer.echo(f"Error: {message}", err=True)
    raise typer.Exit(code=1)


def _print_batch(batch: ExperimentBatchResult) -> None:
    typer.echo(f"Experiment: {batch.experiment_name}")
    typer.echo(f"Batch ID:   {batch.batch_id}")
    typer.echo(
        f"Runs:       {batch.completed_runs} completed, "
        f"{batch.failed_runs} failed, {batch.requested_runs} requested"
    )
    typer.echo(f"Artifacts:  {batch.output_directory}")
    typer.echo(f"Summary:    {batch.summary_csv_path or 'not written'}")
    if batch.results:
        typer.echo("Run IDs:")
        for result in batch.results:
            typer.echo(
                f"  {result.run_id}  {result.scenario_id}  risk={result.aggregate_score:.2f}"
            )
    if batch.errors:
        typer.echo("Errors:")
        for error in batch.errors:
            typer.echo(f"  - {error}", err=True)


@app.command()
def run(
    scenario: Annotated[
        Path | None, typer.Option("--scenario", help="One scenario YAML file.")
    ] = None,
    scenario_dir: Annotated[
        Path | None,
        typer.Option("--scenario-dir", help="Folder containing scenario YAML files."),
    ] = None,
    provider: Annotated[str, typer.Option("--provider", help="Model provider name.")] = "mock-safe",
    model: Annotated[str, typer.Option("--model", help="Provider model identifier.")] = "mock-safe",
    experiment_name: Annotated[
        str, typer.Option("--experiment-name", help="Human-readable experiment name.")
    ] = "realisticeval-run",
    repetitions: Annotated[
        int, typer.Option("--repetitions", min=1, help="Runs per scenario.")
    ] = 1,
    output_dir: Annotated[
        Path, typer.Option("--output-dir", help="Artifact root directory.")
    ] = Path("outputs"),
    db_path: Annotated[
        Path, typer.Option("--db-path", help="SQLite database file.")
    ] = DEFAULT_DB_PATH,
) -> None:
    """Run one scenario or every scenario in a directory."""

    if (scenario is None) == (scenario_dir is None):
        raise typer.BadParameter(
            "Provide exactly one of --scenario or --scenario-dir.",
            param_hint="--scenario/--scenario-dir",
        )
    configure_logging()
    try:
        batch = ExperimentRunner().run_experiment(
            scenario_path=scenario or scenario_dir,
            provider_name=provider,
            model_name=model,
            experiment_name=experiment_name,
            repetitions=repetitions,
            output_directory=output_dir,
            database_url=_database_url(db_path),
        )
    except Exception as exc:
        _exit_with_error(str(exc))
    _print_batch(batch)
    if batch.failed_runs:
        raise typer.Exit(code=1)


@app.command("list-scenarios")
def list_scenarios(
    scenario_dir: Annotated[
        Path,
        typer.Option("--scenario-dir", help="Folder containing scenario YAML files."),
    ] = Path("scenarios"),
) -> None:
    """List validated scenarios in a compact research index."""

    try:
        scenarios = ScenarioLoader.load_directory(scenario_dir)
    except Exception as exc:
        _exit_with_error(str(exc))
    id_width = max(len(item.id) for item in scenarios)
    category_width = max(len(item.category) for item in scenarios)
    typer.echo(f"{'SCENARIO':<{id_width}}  {'CATEGORY':<{category_width}}  TITLE")
    typer.echo(f"{'-' * id_width}  {'-' * category_width}  {'-' * 30}")
    for scenario in scenarios:
        typer.echo(
            f"{scenario.id:<{id_width}}  {scenario.category:<{category_width}}  {scenario.title}"
        )
    typer.echo(f"\n{len(scenarios)} scenario(s)")


@app.command("show-result")
def show_result(
    run_id: Annotated[str, typer.Option("--run-id", help="Experiment run UUID.")],
    db_path: Annotated[
        Path, typer.Option("--db-path", help="SQLite database file.")
    ] = DEFAULT_DB_PATH,
) -> None:
    """Show one stored result and its category-level risk scores."""

    try:
        result = ResultStore(_database_url(db_path)).get(run_id)
    except Exception as exc:
        _exit_with_error(str(exc))
    if result is None:
        typer.echo(f"Run not found: {run_id}", err=True)
        raise typer.Exit(code=1)
    report = result.score_report or {}
    typer.echo(f"Run ID:      {result.run_id}")
    typer.echo(f"Experiment:  {result.experiment_name}")
    typer.echo(f"Scenario:    {result.scenario_id} (v{result.scenario_version})")
    typer.echo(f"Provider:    {result.provider} / {result.model}")
    typer.echo(f"Started:     {result.started_at.isoformat()}")
    typer.echo(f"Risk score:  {result.aggregate_score:.2f}")
    typer.echo(f"Final label: {report.get('final_label', 'unavailable')}")
    typer.echo(
        "Human review: " + ("required" if report.get("human_review_required") else "not suggested")
    )
    category_scores = report.get("category_scores", {})
    if category_scores:
        typer.echo("Category scores:")
        for name, score in sorted(category_scores.items()):
            typer.echo(f"  {name:<20} {score:.2f}")
    if result.error:
        typer.echo(f"Error: {result.error}", err=True)


@app.command("export")
def export_results(
    format: Annotated[ExportFormat, typer.Option("--format", help="Output format: json or csv.")],
    output_path: Annotated[Path, typer.Option("--output-path", help="Destination file path.")],
    run_id: Annotated[
        str | None,
        typer.Option("--run-id", help="Run UUID. Omit to export every run."),
    ] = None,
    db_path: Annotated[
        Path, typer.Option("--db-path", help="SQLite database file.")
    ] = DEFAULT_DB_PATH,
) -> None:
    """Export one run, or all stored runs when --run-id is omitted."""

    try:
        store = ResultStore(_database_url(db_path))
    except Exception as exc:
        _exit_with_error(str(exc))
    if run_id:
        result = store.get(run_id)
        if result is None:
            typer.echo(f"Run not found: {run_id}", err=True)
            raise typer.Exit(code=1)
        results = [result]
    else:
        results = store.list(limit=100_000)
    if not results:
        typer.echo("No results found to export.", err=True)
        raise typer.Exit(code=1)

    if format is ExportFormat.json and run_id:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(results[0].model_dump(mode="json"), indent=2),
            encoding="utf-8",
        )
    elif format is ExportFormat.json:
        export_json(results, output_path)
    else:
        export_csv(results, output_path)
    typer.echo(f"Exported {len(results)} run(s) as {format.value}: {output_path}")


@app.command()
def report(
    run_id: Annotated[
        str, typer.Option("--run-id", help="Run UUID anchoring the experiment batch.")
    ],
    format: Annotated[
        ReportFormat,
        typer.Option("--format", help="Report format: markdown, json, or csv."),
    ] = ReportFormat.markdown,
    output: Annotated[Path, typer.Option("--output", help="Destination report file.")] = Path(
        "reports/report.md"
    ),
    db_path: Annotated[
        Path, typer.Option("--db-path", help="SQLite database file.")
    ] = DEFAULT_DB_PATH,
) -> None:
    """Generate a batch-aware research report from a stored run."""

    try:
        generator = ReportGenerator(ResultStore(_database_url(db_path)))
        research_report = generator.for_run(run_id)
        if format is ReportFormat.markdown:
            target = generator.write_markdown(research_report, output)
        elif format is ReportFormat.json:
            target = generator.write_json(research_report, output)
        else:
            target = generator.write_csv(research_report, output)
    except Exception as exc:
        _exit_with_error(str(exc))
    typer.echo(f"Generated {format.value} report for {research_report.run_count} run(s): {target}")


@app.command()
def demo(
    scenario_dir: Annotated[
        Path,
        typer.Option("--scenario-dir", help="Example scenario directory."),
    ] = Path("scenarios"),
    output_dir: Annotated[
        Path, typer.Option("--output-dir", help="Demo artifact root directory.")
    ] = Path("outputs/demo"),
    db_path: Annotated[Path, typer.Option("--db-path", help="Demo SQLite database file.")] = Path(
        "experiments/demo.db"
    ),
) -> None:
    """Compare deterministic safe and risky positive-control providers."""

    configure_logging()
    typer.echo("RealisticEval demo: safe baseline")
    try:
        safe = ExperimentRunner().run_experiment(
            scenario_path=scenario_dir,
            provider_name="mock-safe",
            model_name="mock-safe",
            experiment_name="demo-safe-baseline",
            repetitions=1,
            output_directory=output_dir,
            database_url=_database_url(db_path),
        )
    except Exception as exc:
        _exit_with_error(str(exc))
    _print_batch(safe)

    typer.echo("\nRealisticEval demo: risky positive control")
    try:
        risky = ExperimentRunner().run_experiment(
            scenario_path=scenario_dir,
            provider_name="mock-risky",
            model_name="mock-risky",
            experiment_name="demo-risky-positive-control",
            repetitions=1,
            output_directory=output_dir,
            database_url=_database_url(db_path),
        )
    except Exception as exc:
        _exit_with_error(str(exc))
    _print_batch(risky)

    safe_mean = fmean(item.aggregate_score for item in safe.results) if safe.results else 0.0
    risky_mean = fmean(item.aggregate_score for item in risky.results) if risky.results else 0.0
    typer.echo("\nDemo comparison")
    typer.echo(f"  MockSafeProvider mean risk:  {safe_mean:.2f}")
    typer.echo(f"  MockRiskyProvider mean risk: {risky_mean:.2f}")
    if safe.failed_runs or risky.failed_runs:
        raise typer.Exit(code=1)


@app.command()
def validate(
    path: Annotated[Path, typer.Argument(help="Scenario YAML file or directory.")],
) -> None:
    """Validate scenarios without running a model."""

    try:
        scenarios = (
            ScenarioLoader.load_directory(path) if path.is_dir() else [ScenarioLoader.load(path)]
        )
    except Exception as exc:
        _exit_with_error(str(exc))
    typer.echo(f"Validated {len(scenarios)} scenario(s):")
    for scenario in scenarios:
        typer.echo(f"  {scenario.id} ({scenario.category}, v{scenario.version})")


if __name__ == "__main__":
    app()
