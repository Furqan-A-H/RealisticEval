"""Generate the committed mock-provider comparison report."""

from __future__ import annotations

import argparse
from pathlib import Path

from realisticeval.app.reports import ReportGenerator
from realisticeval.app.storage import ResultStore


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--database-url",
        default="sqlite:///experiments/final_scenarios.db",
    )
    parser.add_argument("--output-dir", type=Path, default=Path("reports"))
    args = parser.parse_args()

    store = ResultStore(args.database_url)
    results = [
        result
        for result in store.list(limit=100_000)
        if result.provider in {"mock-safe", "mock-risky"}
    ]
    generator = ReportGenerator(store)
    report = generator.build(
        results,
        experiment_name="RealisticEval Mock Provider Control Comparison",
    )
    stem = args.output_dir / "sample_mock_comparison"
    generator.write_markdown(report, stem.with_suffix(".md"))
    generator.write_json(report, stem.with_suffix(".json"))
    generator.write_csv(report, stem.with_suffix(".csv"))
    print(f"Generated mock comparison report with {report.run_count} runs in {args.output_dir}")


if __name__ == "__main__":
    main()
