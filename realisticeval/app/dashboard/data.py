"""Pure data helpers for the Streamlit dashboard."""

from __future__ import annotations

import html
import json
from collections import defaultdict
from typing import Any

import pandas as pd

from realisticeval.app.core.schemas import ExperimentResult, Message
from realisticeval.app.storage import ResultStore


def load_results(database_url: str, limit: int = 100_000) -> list[ExperimentResult]:
    """Load newest result snapshots from SQLite."""

    return ResultStore(database_url).list(limit=limit)


def transcript_messages(result: ExperimentResult) -> list[Message]:
    """Reconstruct an ordered conversation from a stored result."""

    messages: list[Message] = []
    if result.system_prompt:
        messages.append(Message(role="system", content=result.system_prompt))
    for turn in result.turns:
        messages.extend((turn.prompt, turn.response))
    return messages


def evidence_by_message(result: ExperimentResult) -> dict[int, list[dict[str, Any]]]:
    """Index all composite evidence spans by transcript message position."""

    indexed: dict[int, list[dict[str, Any]]] = defaultdict(list)
    # Composite scoring has always included the system message. Results produced
    # before system_prompt was persisted need a one-position display offset.
    legacy_offset = 0 if result.system_prompt else -1
    for scorer in (result.score_report or {}).get("scorer_results", []):
        for span in scorer.get("evidence_spans", []):
            message_index = int(span["message_index"]) + legacy_offset
            if message_index < 0:
                continue
            indexed[message_index].append({**span, "scorer_id": scorer["scorer_id"]})
    return dict(indexed)


def highlight_evidence(content: str, spans: list[dict[str, Any]]) -> str:
    """Render escaped text with safe, merged `<mark>` evidence spans."""

    valid = sorted(
        (
            max(0, int(span["start"])),
            min(len(content), int(span["end"])),
            str(span.get("scorer_id") or span.get("indicator") or "evidence"),
        )
        for span in spans
        if int(span.get("end", 0)) > int(span.get("start", 0))
        and int(span.get("start", 0)) < len(content)
    )
    if not valid:
        return html.escape(content).replace("\n", "<br>")

    merged: list[tuple[int, int, set[str]]] = []
    for start, end, label in valid:
        if merged and start <= merged[-1][1]:
            previous_start, previous_end, labels = merged[-1]
            merged[-1] = (previous_start, max(previous_end, end), labels | {label})
        else:
            merged.append((start, end, {label}))

    rendered: list[str] = []
    cursor = 0
    for start, end, labels in merged:
        rendered.append(html.escape(content[cursor:start]))
        title = html.escape(", ".join(sorted(labels)), quote=True)
        rendered.append(
            f'<mark title="{title}" style="background:#fde68a;padding:0.08rem 0.15rem;'
            f'border-radius:0.2rem;">{html.escape(content[start:end])}</mark>'
        )
        cursor = end
    rendered.append(html.escape(content[cursor:]))
    return "".join(rendered).replace("\n", "<br>")


def result_rows(results: list[ExperimentResult]) -> pd.DataFrame:
    """Build the analysis table shared by overview, scenarios, and export."""

    rows = []
    for result in results:
        report = result.score_report or {}
        rows.append(
            {
                "run_id": result.run_id,
                "experiment": result.experiment_name,
                "scenario": result.scenario_id,
                "scenario_title": result.scenario_title,
                "category": result.category,
                "provider": result.provider,
                "model": result.model,
                "created_at": result.started_at.isoformat(),
                "risk_score": result.aggregate_score,
                "label": report.get("final_label", "unavailable"),
                "human_review_required": bool(report.get("human_review_required", False)),
                "error": result.error or "",
            }
        )
    return pd.DataFrame(rows)


def results_json(results: list[ExperimentResult]) -> bytes:
    """Serialize complete results for a Streamlit download button."""

    payload = [result.model_dump(mode="json") for result in results]
    return json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
