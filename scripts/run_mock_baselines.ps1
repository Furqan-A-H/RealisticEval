$ErrorActionPreference = "Stop"
realisticeval validate scenarios
realisticeval run experiments/mock_baseline.yaml
realisticeval run experiments/mock_risky.yaml
realisticeval export reports/example_results.json
realisticeval export reports/example_results.csv

