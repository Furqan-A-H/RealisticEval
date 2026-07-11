"""Application service shared by CLI and API."""

from __future__ import annotations

from pathlib import Path

from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.core.schemas import ExperimentConfig, ExperimentResult
from realisticeval.app.models import create_provider
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scorers import RuleBasedScorer
from realisticeval.app.storage import ResultStore


def run_experiment(
    config: ExperimentConfig,
    *,
    store: ResultStore | None = None,
    base_directory: str | Path = ".",
) -> list[ExperimentResult]:
    """Resolve scenarios, execute them, and optionally persist results."""

    base = Path(base_directory)
    provider = create_provider(config.provider, config.model, config.provider_options)
    runner = ExperimentRunner(provider, [RuleBasedScorer()])
    scenarios = []
    for configured_path in config.scenario_paths:
        path = base / configured_path
        scenarios.extend(
            ScenarioLoader.load_directory(path) if path.is_dir() else [ScenarioLoader.load(path)]
        )
    results = [runner.run(scenario, config) for scenario in scenarios]
    if store:
        for result in results:
            store.save(result)
    return results
