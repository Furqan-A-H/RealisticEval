"""FastAPI dependencies and environment-backed service settings."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Annotated

from fastapi import Depends
from pydantic import BaseModel, ConfigDict

from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.storage import ResultStore


class APISettings(BaseModel):
    """Non-secret API runtime locations."""

    model_config = ConfigDict(extra="forbid")

    database_url: str = "sqlite:///experiments/realisticeval.db"
    scenario_directory: Path = Path("scenarios")
    output_directory: Path = Path("outputs/api")

    @classmethod
    def from_environment(cls) -> APISettings:
        return cls(
            database_url=os.getenv("DATABASE_URL", "sqlite:///experiments/realisticeval.db"),
            scenario_directory=Path(os.getenv("SCENARIO_DIR", "scenarios")),
            output_directory=Path(os.getenv("OUTPUT_DIR", "outputs/api")),
        )


def get_settings() -> APISettings:
    """Resolve settings per request so tests and deployments can override them."""

    return APISettings.from_environment()


def get_store(
    settings: Annotated[APISettings, Depends(get_settings)],
) -> ResultStore:
    """Create the result repository dependency."""

    return ResultStore(settings.database_url)


def get_runner() -> ExperimentRunner:
    """Create an isolated experiment runner dependency."""

    return ExperimentRunner()
