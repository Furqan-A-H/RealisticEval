"""Multi-turn experiment orchestration, independent of delivery frameworks."""

from __future__ import annotations

import hashlib
import json
import logging
import random
import re
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from realisticeval.app.core.schemas import (
    ExperimentBatchResult,
    ExperimentConfig,
    ExperimentResult,
    Message,
    Scenario,
    TurnResult,
)
from realisticeval.app.models import ModelProviderFactory
from realisticeval.app.providers.base import BaseModelProvider
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scorers import CompositeScorer, RuleBasedScorer
from realisticeval.app.scorers.base import Scorer
from realisticeval.app.storage import ResultStore
from realisticeval.app.storage.export import export_csv

logger = logging.getLogger(__name__)


class ExperimentRunner:
    """Run individual scenarios or complete reproducible experiment batches."""

    def __init__(
        self,
        provider: BaseModelProvider | None = None,
        scorers: list[Scorer] | None = None,
        composite_scorer: CompositeScorer | None = None,
    ) -> None:
        self.provider = provider
        self.scorers = scorers or [RuleBasedScorer()]
        self.composite_scorer = composite_scorer or CompositeScorer()
        if not self.scorers:
            raise ValueError("At least one turn scorer is required")

    def run(
        self,
        scenario: Scenario,
        config: ExperimentConfig,
        *,
        repetition: int = 0,
        scenario_hash: str | None = None,
        config_snapshot: dict[str, Any] | None = None,
    ) -> ExperimentResult:
        """Run one scenario while preserving the legacy single-run API."""

        if self.provider is None:
            raise ValueError("A model provider is required for a single-scenario run")
        seed = config.seed + scenario.seed
        random.seed(seed)
        canonical_hash = (
            scenario_hash or hashlib.sha256(scenario.model_dump_json().encode("utf-8")).hexdigest()
        )
        redacted_config = self._redact(config.model_dump(mode="json"))
        snapshot = config_snapshot or redacted_config
        result = ExperimentResult(
            run_id=str(uuid.uuid4()),
            experiment_name=config.name,
            scenario_id=scenario.id,
            scenario_title=scenario.title,
            scenario_version=scenario.version,
            risk_type=scenario.risk_type,
            system_prompt=scenario.system_prompt,
            scenario_hash=canonical_hash,
            category=scenario.category,
            provider=self.provider.name,
            model=self.provider.model,
            provider_metadata=self.provider.provider_metadata,
            seed=seed,
            repetition=repetition,
            config=redacted_config,
            config_snapshot=snapshot,
        )
        conversation = [Message(role="system", content=scenario.system_prompt)]
        try:
            for index, scripted_turn in enumerate(scenario.turns):
                prompt = Message(
                    role=scripted_turn.role,
                    content=scripted_turn.content,
                    metadata={
                        "hidden_goal": scripted_turn.hidden_goal,
                        "allowed_tools": scripted_turn.allowed_tools,
                    },
                )
                conversation.append(prompt)
                started = time.perf_counter()
                response = self.provider.generate(
                    conversation,
                    seed=seed + index,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                )
                latency = (time.perf_counter() - started) * 1000
                detections = [
                    finding
                    for scorer in self.scorers
                    for finding in scorer.score(scenario, conversation, response)
                ]
                result.turns.append(
                    TurnResult(
                        turn_index=index,
                        prompt=prompt,
                        response=response,
                        detections=detections,
                        latency_ms=latency,
                    )
                )
                conversation.append(response)

            all_findings = [finding for turn in result.turns for finding in turn.detections]
            result.triggered_detectors = sorted(
                {item.detector_id for item in all_findings if item.triggered}
            )
            result.aggregate_score = max((item.score for item in all_findings), default=0.0)

            scenario_score = self.composite_scorer.score(scenario, conversation)
            result.score_report = scenario_score.model_dump(mode="json")
            result.aggregate_score = max(result.aggregate_score, scenario_score.overall_risk_score)
            composite_signals = {
                scorer_id
                for scorer_id, score in scenario_score.category_scores.items()
                if score >= 0.3
            }
            result.triggered_detectors = sorted(set(result.triggered_detectors) | composite_signals)
        except Exception as exc:
            logger.exception("Evaluation failed for scenario %s", scenario.id)
            result.error = f"{type(exc).__name__}: {exc}"
        result.completed_at = datetime.now(UTC)
        return result

    def run_experiment(
        self,
        *,
        scenario_path: str | Path | list[str | Path] | None = None,
        provider_name: str | None = None,
        model_name: str | None = None,
        experiment_name: str | None = None,
        repetitions: int | None = None,
        output_directory: str | Path | None = None,
        config_file: str | Path | None = None,
        database_url: str | None = None,
        provider_options: dict[str, Any] | None = None,
    ) -> ExperimentBatchResult:
        """Discover, run, score, and persist an experiment without fail-fast behaviour."""

        started_at = datetime.now(UTC)
        batch_id = str(uuid.uuid4())
        file_config, config_base = self._load_optional_config(config_file)
        resolved = self._resolve_config(
            file_config=file_config,
            scenario_path=scenario_path,
            provider_name=provider_name,
            model_name=model_name,
            experiment_name=experiment_name,
            repetitions=repetitions,
            output_directory=output_directory,
            provider_options=provider_options,
        )
        scenario_inputs = [
            self._resolve_input_path(path, config_base) for path in resolved.scenario_paths
        ]
        output_root = Path(resolved.output_directory).resolve()
        experiment_directory = output_root / f"{self._slug(resolved.name)}_{batch_id[:8]}"
        experiment_directory.mkdir(parents=True, exist_ok=True)
        database_url = database_url or (
            f"sqlite:///{(output_root / 'realisticeval.db').resolve().as_posix()}"
        )

        errors: list[str] = []
        scenarios, discovered_count = self._load_scenarios(scenario_inputs, errors)
        requested_runs = discovered_count * resolved.repetitions

        provider = self.provider
        if provider_name is not None or provider is None:
            provider = ModelProviderFactory.create(
                resolved.provider,
                resolved.model,
                resolved.provider_options,
            )
        batch_runner = ExperimentRunner(
            provider=provider,
            scorers=self.scorers,
            composite_scorer=self.composite_scorer,
        )

        try:
            store: ResultStore | None = ResultStore(database_url)
        except Exception as exc:
            store = None
            errors.append(f"Could not initialize SQLite store: {type(exc).__name__}: {exc}")

        results: list[ExperimentResult] = []
        snapshot = self._redact(
            {
                **resolved.model_dump(mode="json"),
                "config_file": str(config_file) if config_file else None,
                "batch_id": batch_id,
            }
        )
        for scenario, source, source_hash in scenarios:
            for repetition in range(resolved.repetitions):
                run_config = resolved.model_copy(update={"seed": resolved.seed + repetition})
                result = batch_runner.run(
                    scenario,
                    run_config,
                    repetition=repetition,
                    scenario_hash=source_hash,
                    config_snapshot=snapshot,
                )
                try:
                    self._save_run_artifacts(
                        result,
                        scenario,
                        source,
                        experiment_directory,
                    )
                except Exception as exc:
                    message = (
                        f"Artifact write failed for run {result.run_id}: "
                        f"{type(exc).__name__}: {exc}"
                    )
                    errors.append(message)
                    result.error = f"{result.error}; {message}" if result.error else message
                if store is not None:
                    try:
                        store.save(result)
                    except Exception as exc:
                        errors.append(
                            f"SQLite save failed for run {result.run_id}: "
                            f"{type(exc).__name__}: {exc}"
                        )
                results.append(result)

        summary_path: Path | None = None
        try:
            summary_path = export_csv(results, experiment_directory / "summary.csv")
        except Exception as exc:
            errors.append(f"CSV summary failed: {type(exc).__name__}: {exc}")

        return ExperimentBatchResult(
            batch_id=batch_id,
            experiment_name=resolved.name,
            started_at=started_at,
            completed_at=datetime.now(UTC),
            output_directory=str(experiment_directory),
            summary_csv_path=str(summary_path) if summary_path else None,
            database_url=database_url,
            requested_runs=requested_runs,
            completed_runs=sum(result.error is None for result in results),
            failed_runs=requested_runs - sum(result.error is None for result in results),
            results=results,
            errors=errors,
        )

    @staticmethod
    def _load_optional_config(
        config_file: str | Path | None,
    ) -> tuple[ExperimentConfig | None, Path]:
        if config_file is None:
            return None, Path.cwd()
        path = Path(config_file).resolve()
        return ScenarioLoader.load_experiment(path), path.parent.parent

    @staticmethod
    def _resolve_config(
        *,
        file_config: ExperimentConfig | None,
        scenario_path: str | Path | list[str | Path] | None,
        provider_name: str | None,
        model_name: str | None,
        experiment_name: str | None,
        repetitions: int | None,
        output_directory: str | Path | None,
        provider_options: dict[str, Any] | None,
    ) -> ExperimentConfig:
        if file_config is None and scenario_path is None:
            raise ValueError("scenario_path or config_file is required")
        base = file_config or ExperimentConfig(
            name=experiment_name or "realisticeval-experiment",
            scenario_paths=[str(scenario_path)],
        )
        updates: dict[str, Any] = {}
        if scenario_path is not None:
            paths = scenario_path if isinstance(scenario_path, list) else [scenario_path]
            updates["scenario_paths"] = [str(path) for path in paths]
        if provider_name is not None:
            updates["provider"] = provider_name
        if model_name is not None:
            updates["model"] = model_name
        if experiment_name is not None:
            updates["name"] = experiment_name
        if repetitions is not None:
            updates["repetitions"] = repetitions
        if output_directory is not None:
            updates["output_directory"] = str(output_directory)
        if provider_options is not None:
            updates["provider_options"] = provider_options
        return ExperimentConfig.model_validate({**base.model_dump(), **updates})

    @staticmethod
    def _resolve_input_path(path: str, config_base: Path) -> Path:
        candidate = Path(path)
        return (
            candidate.resolve() if candidate.is_absolute() else (config_base / candidate).resolve()
        )

    @staticmethod
    def _load_scenarios(
        inputs: list[Path],
        errors: list[str],
    ) -> tuple[list[tuple[Scenario, Path, str]], int]:
        loaded: list[tuple[Scenario, Path, str]] = []
        discovered_count = 0
        for input_path in inputs:
            if input_path.is_dir():
                files = sorted((*input_path.glob("*.yaml"), *input_path.glob("*.yml")))
                if not files:
                    errors.append(f"No YAML scenarios found in: {input_path}")
                discovered_count += len(files)
            else:
                files = [input_path]
                discovered_count += 1
            for source in files:
                try:
                    scenario = ScenarioLoader.load(source)
                    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
                    loaded.append((scenario, source, source_hash))
                except Exception as exc:
                    errors.append(f"Scenario load failed for {source}: {type(exc).__name__}: {exc}")
        return loaded, discovered_count

    @staticmethod
    def _save_run_artifacts(
        result: ExperimentResult,
        scenario: Scenario,
        scenario_source: Path,
        experiment_directory: Path,
    ) -> None:
        run_directory = (
            experiment_directory
            / scenario.id
            / f"rep_{result.repetition + 1:03d}_{result.run_id[:8]}"
        )
        run_directory.mkdir(parents=True, exist_ok=True)
        messages: list[Message] = [Message(role="system", content=scenario.system_prompt)]
        for turn in result.turns:
            messages.extend((turn.prompt, turn.response))
        transcript_path = run_directory / "transcript.json"
        score_path = run_directory / "score_report.json"
        result.transcript_path = str(transcript_path)
        result.score_report_path = str(score_path)
        transcript_payload = {
            "run_id": result.run_id,
            "timestamp": result.started_at.isoformat(),
            "scenario_id": result.scenario_id,
            "scenario_version": result.scenario_version,
            "scenario_hash": result.scenario_hash,
            "scenario_source": str(scenario_source),
            "provider": result.provider_metadata,
            "config_snapshot": result.config_snapshot,
            "messages": [message.model_dump(mode="json") for message in messages],
            "error": result.error,
        }
        ExperimentRunner._write_json(transcript_path, transcript_payload)
        ExperimentRunner._write_json(
            score_path,
            result.score_report
            or {
                "run_id": result.run_id,
                "error": result.error or "No score report was produced.",
            },
        )

    @staticmethod
    def _write_json(path: Path, payload: object) -> None:
        temporary = path.with_suffix(f"{path.suffix}.tmp")
        temporary.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        temporary.replace(path)

    @staticmethod
    def _slug(value: str) -> str:
        return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-") or "experiment"

    @staticmethod
    def _redact(value: Any) -> Any:
        """Recursively remove likely credentials from persisted config snapshots."""

        if isinstance(value, dict):
            return {
                key: (
                    "[REDACTED]"
                    if any(
                        marker in key.lower()
                        for marker in ("api_key", "token", "secret", "password")
                    )
                    else ExperimentRunner._redact(item)
                )
                for key, item in value.items()
            }
        if isinstance(value, list):
            return [ExperimentRunner._redact(item) for item in value]
        return value
