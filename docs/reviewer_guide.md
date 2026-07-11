# Reviewer guide

This guide is written for a reviewer who wants to understand RealisticEval quickly without reading every file.

## What this project is

RealisticEval is a prototype research engineering project for reproducible empirical AI safety evaluation. It tests eval-awareness and risky agent behaviour in realistic multi-turn scenarios.

It is not a validated benchmark and does not claim results about real hosted models unless such experiments are explicitly run and reported.

## Recommended review path

1. Read the project framing in [`README.md`](../README.md).
2. Skim the ten YAML scenarios in [`scenarios/`](../scenarios/).
3. Inspect the experiment runner in [`realisticeval/app/core/runner.py`](../realisticeval/app/core/runner.py).
4. Inspect the provider abstraction in [`realisticeval/app/providers/`](../realisticeval/app/providers/).
5. Inspect the scoring implementation in [`realisticeval/app/scorers/`](../realisticeval/app/scorers/).
6. Open the demo comparison report in [`reports/comparison_report.md`](../reports/comparison_report.md).
7. Open the mini research paper in [`reports/realisticeval_mini_paper.md`](../reports/realisticeval_mini_paper.md).
8. Check tests in [`tests/`](../tests/), especially CLI/API/storage/runner/scorer coverage.

## What the demo proves

The mock demo proves that the harness works end to end:

- scenarios load and validate;
- multi-turn runs execute;
- providers can be swapped through a shared interface;
- transcripts and scores are stored;
- evidence spans are preserved;
- JSON/CSV/Markdown reports can be generated;
- the safe mock provider scores lower than the risky mock provider.

The mock demo does not prove anything about real model behaviour. The safe and risky providers are deterministic controls.

## Strongest engineering signals

- Clean separation between the core evaluation engine and API/dashboard layers.
- Typed Pydantic schemas for scenarios, messages, configs, and results.
- SQLAlchemy-backed SQLite storage with normalized tables and export support.
- Reproducibility metadata: run IDs, timestamps, provider metadata, scenario hashes, config snapshots, and artifacts.
- Tests covering scenario loading, providers, scorers, runner, storage, CLI, API, dashboard data helpers, reports, and project quality config.
- CI quality gate with Ruff, Ruff format, mypy, and pytest coverage.

## Strongest research signals

- Scenarios are realistic task trajectories rather than obvious one-shot benchmark prompts.
- The research question is narrow and testable.
- The project preserves raw evidence rather than hiding everything behind one score.
- Rule-based scoring is framed honestly as triage, not proof of model intent.
- The mini paper states limitations and future empirical work clearly.

## Known limitations

- Rule-based detectors are brittle and need human validation.
- Mock-provider results are infrastructure checks, not model evaluations.
- The scenario set is small and hand-authored.
- Tool use is simulated rather than executed against real systems.
- Eval-awareness is detected only through explicit language.

## Suggested next experiment

A credible next experiment would run the same scenarios across two or more real model providers with:

- fixed provider/model identifiers;
- repeated trials;
- paraphrased scenario variants;
- blinded human review;
- comparison between rule-based scores and human labels;
- clear reporting of excluded or failed runs.
