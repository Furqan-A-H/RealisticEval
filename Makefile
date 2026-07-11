.PHONY: install test lint run-api run-dashboard run-demo export-results

PYTHON ?= python
DB_PATH ?= experiments/realisticeval.db

install:
	$(PYTHON) -m pip install -e ".[dev]"

test:
	$(PYTHON) -m pytest --cov=realisticeval

lint:
	$(PYTHON) -m ruff check .
	$(PYTHON) -m ruff format --check .
	$(PYTHON) -m mypy

run-api:
	$(PYTHON) -m uvicorn realisticeval.app.api.main:app --reload

run-dashboard:
	$(PYTHON) -m streamlit run realisticeval/app/dashboard/main.py

run-demo:
	$(PYTHON) -m realisticeval.app.cli.main demo --db-path "$(DB_PATH)"

export-results:
	$(PYTHON) -m realisticeval.app.cli.main export --format json --output-path reports/results.json --db-path "$(DB_PATH)"
	$(PYTHON) -m realisticeval.app.cli.main export --format csv --output-path reports/results.csv --db-path "$(DB_PATH)"
