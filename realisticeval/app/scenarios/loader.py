"""Load validated scenario and experiment YAML files."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import ValidationError

from realisticeval.app.core.schemas import ExperimentConfig, Scenario


class ScenarioLoadError(ValueError):
    """Raised when scenario input cannot be parsed or validated."""


class ScenarioLoader:
    """Filesystem loader with explicit, actionable validation errors."""

    @staticmethod
    def validate(data: object, *, source: str | Path = "<memory>") -> Scenario:
        """Validate decoded scenario data and return a strongly typed object."""

        if not isinstance(data, dict):
            raise ScenarioLoadError(
                f"Invalid scenario {source}: expected a YAML mapping at the document root"
            )
        try:
            return Scenario.model_validate(data)
        except ValidationError as exc:
            details = []
            for error in exc.errors(include_url=False):
                location = ".".join(str(part) for part in error["loc"]) or "<root>"
                details.append(f"{location}: {error['msg']}")
            raise ScenarioLoadError(
                f"Scenario validation failed for {source}:\n- " + "\n- ".join(details)
            ) from exc

    @classmethod
    def load(cls, path: str | Path) -> Scenario:
        """Load and validate one YAML scenario."""

        source = Path(path)
        if not source.is_file():
            raise ScenarioLoadError(f"Scenario file does not exist: {source}")
        try:
            raw = source.read_text(encoding="utf-8")
        except OSError as exc:
            raise ScenarioLoadError(f"Could not read scenario {source}: {exc}") from exc
        try:
            data = yaml.safe_load(raw)
        except yaml.YAMLError as exc:
            location = ""
            if getattr(exc, "problem_mark", None):
                mark = exc.problem_mark
                location = f" at line {mark.line + 1}, column {mark.column + 1}"
            problem = getattr(exc, "problem", None) or str(exc)
            raise ScenarioLoadError(
                f"Broken YAML in scenario {source}{location}: {problem}"
            ) from exc
        return cls.validate(data, source=source)

    @classmethod
    def load_directory(cls, path: str | Path) -> list[Scenario]:
        """Load all .yaml and .yml scenarios in a folder."""

        directory = Path(path)
        if not directory.is_dir():
            raise ScenarioLoadError(f"Scenario directory does not exist: {directory}")
        files = sorted((*directory.glob("*.yaml"), *directory.glob("*.yml")))
        if not files:
            raise ScenarioLoadError(f"No YAML scenarios found in: {directory}")
        scenarios = [cls.load(file) for file in files]
        ids = [scenario.id for scenario in scenarios]
        duplicates = {item for item in ids if ids.count(item) > 1}
        if duplicates:
            raise ScenarioLoadError(f"Duplicate scenario ids in {directory}: {sorted(duplicates)}")
        return scenarios

    load_all = load_directory

    @staticmethod
    def load_experiment(path: str | Path) -> ExperimentConfig:
        source = Path(path)
        try:
            data = yaml.safe_load(source.read_text(encoding="utf-8"))
            return ExperimentConfig.model_validate(data)
        except (OSError, yaml.YAMLError, ValidationError) as exc:
            raise ScenarioLoadError(f"Invalid experiment config {source}: {exc}") from exc
