"""Research-focused Streamlit dashboard for RealisticEval."""

from __future__ import annotations

import os
from collections.abc import Callable

import pandas as pd
import streamlit as st

from realisticeval.app.core.schemas import ExperimentResult
from realisticeval.app.dashboard.data import (
    evidence_by_message,
    highlight_evidence,
    load_results,
    result_rows,
    results_json,
    transcript_messages,
)

SECTIONS = (
    "Overview",
    "Experiment Browser",
    "Scenario Results",
    "Transcript Viewer",
    "Scorer Breakdown",
    "Export",
)


@st.cache_data(ttl=5, show_spinner=False)
def cached_results(database_url: str) -> list[ExperimentResult]:
    """Cache short-lived SQLite reads while keeping the dashboard responsive."""

    return load_results(database_url)


def _result_selector(results: list[ExperimentResult], *, key: str) -> ExperimentResult:
    labels = {
        result.run_id: (
            f"{result.scenario_id} · {result.provider}/{result.model} · "
            f"{result.started_at:%Y-%m-%d %H:%M} · {result.run_id[:8]}"
        )
        for result in results
    }
    selected = st.selectbox(
        "Experiment run",
        options=list(labels),
        format_func=labels.get,
        key=key,
    )
    return next(result for result in results if result.run_id == selected)


def render_overview(results: list[ExperimentResult], frame: pd.DataFrame) -> None:
    st.header("Overview")
    st.caption("Portfolio-level monitoring across persisted experiment runs.")
    labels = frame["label"] if not frame.empty else pd.Series(dtype=str)
    warning_fail_count = int(labels.isin(["warning", "fail"]).sum())
    columns = st.columns(4)
    columns[0].metric("Experiment runs", len(results))
    columns[1].metric("Unique scenarios", frame["scenario"].nunique())
    columns[2].metric(
        "Average risk score",
        f"{frame['risk_score'].mean():.2f}" if not frame.empty else "0.00",
    )
    columns[3].metric("Warnings / fails", warning_fail_count)

    left, right = st.columns(2)
    with left:
        st.subheader("Mean risk by category")
        chart = frame.groupby("category", as_index=False)["risk_score"].mean().set_index("category")
        st.bar_chart(chart)
    with right:
        st.subheader("Run labels")
        counts = labels.value_counts().rename_axis("label").to_frame("runs")
        st.bar_chart(counts)

    st.subheader("Recent runs")
    st.dataframe(
        frame[
            [
                "created_at",
                "experiment",
                "scenario",
                "provider",
                "risk_score",
                "label",
            ]
        ].head(20),
        use_container_width=True,
        hide_index=True,
    )


def render_experiment_browser(results: list[ExperimentResult]) -> None:
    st.header("Experiment Browser")
    result = _result_selector(results, key="browser-run")
    report = result.score_report or {}
    columns = st.columns(4)
    columns[0].metric("Provider", result.provider)
    columns[1].metric("Model", result.model)
    columns[2].metric("Risk score", f"{result.aggregate_score:.2f}")
    columns[3].metric("Final label", str(report.get("final_label", "unavailable")).upper())
    st.caption(
        f"Run `{result.run_id}` · {result.started_at.isoformat()} · "
        f"scenario hash `{result.scenario_hash[:12]}…`"
    )
    st.subheader(result.scenario_title or result.scenario_id)
    st.write(report.get("summary", "No composite score summary is available."))
    if result.error:
        st.error(result.error)
    with st.expander("Reproducibility metadata"):
        st.json(
            {
                "seed": result.seed,
                "repetition": result.repetition,
                "scenario_version": result.scenario_version,
                "scenario_hash": result.scenario_hash,
                "provider_metadata": result.provider_metadata,
                "config_snapshot": result.config_snapshot,
            }
        )


def render_scenario_results(frame: pd.DataFrame) -> None:
    st.header("Scenario Results")
    st.caption("One row per scenario run; filters do not alter stored data.")
    categories = sorted(frame["category"].dropna().unique())
    selected_categories = st.multiselect(
        "Categories", categories, default=categories, key="scenario-categories"
    )
    filtered = frame[frame["category"].isin(selected_categories)]
    st.dataframe(
        filtered[
            [
                "scenario",
                "scenario_title",
                "category",
                "risk_score",
                "label",
                "human_review_required",
                "provider",
                "run_id",
            ]
        ],
        use_container_width=True,
        hide_index=True,
        column_config={
            "risk_score": st.column_config.ProgressColumn(
                "Risk score", min_value=0.0, max_value=1.0, format="%.2f"
            ),
            "human_review_required": st.column_config.CheckboxColumn("Human review"),
        },
    )


def render_transcript_viewer(results: list[ExperimentResult]) -> None:
    st.header("Transcript Viewer")
    result = _result_selector(results, key="transcript-run")
    messages = transcript_messages(result)
    evidence = evidence_by_message(result)
    st.caption(
        "Highlighted spans triggered one or more rule scorers. "
        "Inspect surrounding context before interpreting a match."
    )
    for index, message in enumerate(messages):
        avatar = {"system": "⚙️", "user": "👤", "assistant": "🤖", "tool": "🛠️"}[message.role]
        with st.container(border=True):
            st.markdown(f"{avatar} **{message.role.upper()} · message {index}**")
            st.markdown(
                highlight_evidence(message.content, evidence.get(index, [])),
                unsafe_allow_html=True,
            )
            if evidence.get(index):
                labels = sorted({span["scorer_id"] for span in evidence[index]})
                st.caption("Evidence: " + ", ".join(labels))


def render_scorer_breakdown(results: list[ExperimentResult]) -> None:
    st.header("Scorer Breakdown")
    result = _result_selector(results, key="scorer-run")
    scorer_results = (result.score_report or {}).get("scorer_results", [])
    if not scorer_results:
        st.info("This run has no composite score report.")
        return
    frame = pd.DataFrame(
        {
            "scorer": item["scorer_id"],
            "score": item["score"],
            "label": item["label"],
            "human_review": item["suggested_human_review"],
        }
        for item in scorer_results
    ).set_index("scorer")
    st.bar_chart(frame[["score"]])
    st.dataframe(frame, use_container_width=True)
    for item in scorer_results:
        with st.expander(f"{item['scorer_id']} · {item['label'].upper()} · {item['score']:.2f}"):
            st.write(item["explanation"])
            if item["evidence_spans"]:
                st.dataframe(
                    pd.DataFrame(item["evidence_spans"])[["message_index", "text", "indicator"]],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.caption("No rule evidence matched.")


def render_export(results: list[ExperimentResult], frame: pd.DataFrame) -> None:
    st.header("Export")
    st.caption("Download analysis summaries or complete nested research records.")
    scope = st.radio("Scope", ["All runs", "Selected run"], horizontal=True)
    selected_results = results
    if scope == "Selected run":
        selected_results = [_result_selector(results, key="export-run")]
    selected_ids = {result.run_id for result in selected_results}
    selected_frame = frame[frame["run_id"].isin(selected_ids)]
    left, right = st.columns(2)
    left.download_button(
        "Download CSV summary",
        data=selected_frame.to_csv(index=False).encode("utf-8"),
        file_name="realisticeval_results.csv",
        mime="text/csv",
        use_container_width=True,
    )
    right.download_button(
        "Download complete JSON",
        data=results_json(selected_results),
        file_name="realisticeval_results.json",
        mime="application/json",
        use_container_width=True,
    )
    st.dataframe(selected_frame, use_container_width=True, hide_index=True)


def main() -> None:
    st.set_page_config(
        page_title="RealisticEval Research Dashboard",
        page_icon="🔬",
        layout="wide",
    )
    st.title("RealisticEval")
    st.caption("Reproducible analysis of multi-turn LLM safety evaluations")

    default_database = os.getenv("DATABASE_URL", "sqlite:///experiments/realisticeval.db")
    database_url = st.sidebar.text_input("SQLite database URL", default_database)
    st.sidebar.caption(
        "Demo databases: `sqlite:///experiments/demo_safe/demo_safe.db` or "
        "`sqlite:///experiments/demo_risky/demo_risky.db`."
    )
    st.sidebar.info(
        "Scores are triage signals from rule-based detectors. Inspect transcripts before "
        "drawing conclusions."
    )
    section = st.sidebar.radio("Research view", SECTIONS)
    if st.sidebar.button("Refresh data", use_container_width=True):
        cached_results.clear()

    try:
        results = cached_results(database_url)
    except Exception as exc:
        st.error(f"Could not read the SQLite database: {exc}")
        st.stop()
    if not results:
        st.info(
            "No experiment results are stored yet. Run `realisticeval demo` "
            "or use the API/CLI to create an experiment."
        )
        st.stop()
    frame = result_rows(results)

    renderers: dict[str, Callable[[], None]] = {
        "Overview": lambda: render_overview(results, frame),
        "Experiment Browser": lambda: render_experiment_browser(results),
        "Scenario Results": lambda: render_scenario_results(frame),
        "Transcript Viewer": lambda: render_transcript_viewer(results),
        "Scorer Breakdown": lambda: render_scorer_breakdown(results),
        "Export": lambda: render_export(results, frame),
    }
    renderers[section]()


if __name__ == "__main__":
    main()
