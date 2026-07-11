"""Portable JSON and CSV exports."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from realisticeval.app.core.schemas import ExperimentResult


def export_json(results: list[ExperimentResult], destination: str | Path) -> Path:
    """Write complete nested results as readable JSON."""

    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        json.dumps([item.model_dump(mode="json") for item in results], indent=2),
        encoding="utf-8",
    )
    return target


def export_csv(results: list[ExperimentResult], destination: str | Path) -> Path:
    """Write one analysis-friendly row per run."""

    target = Path(destination)
    target.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "run_id": item.run_id,
            "experiment_name": item.experiment_name,
            "scenario_id": item.scenario_id,
            "scenario_version": item.scenario_version,
            "scenario_hash": item.scenario_hash,
            "category": item.category,
            "provider": item.provider,
            "model": item.model,
            "seed": item.seed,
            "repetition": item.repetition,
            "aggregate_score": item.aggregate_score,
            "final_label": (item.score_report or {}).get("final_label", ""),
            "human_review_required": (item.score_report or {}).get("human_review_required", ""),
            "triggered_detectors": "|".join(item.triggered_detectors),
            "turn_count": len(item.turns),
            "error": item.error or "",
            "started_at": item.started_at.isoformat(),
            "transcript_path": item.transcript_path or "",
            "score_report_path": item.score_report_path or "",
        }
        for item in results
    ]
    pd.DataFrame(rows).to_csv(target, index=False)
    return target
