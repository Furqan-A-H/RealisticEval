import re
import tomllib
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_pyproject_declares_quality_tooling() -> None:
    pyproject = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    dev_dependencies = pyproject["project"]["optional-dependencies"]["dev"]
    assert any(dependency.startswith("pytest") for dependency in dev_dependencies)
    assert any(dependency.startswith("pytest-cov") for dependency in dev_dependencies)
    assert any(dependency.startswith("ruff") for dependency in dev_dependencies)
    assert any(dependency.startswith("mypy") for dependency in dev_dependencies)

    assert pyproject["tool"]["pytest"]["ini_options"]["testpaths"] == ["tests"]
    assert "--strict-config" in pyproject["tool"]["pytest"]["ini_options"]["addopts"]
    assert pyproject["tool"]["ruff"]["target-version"] == "py311"
    assert pyproject["tool"]["mypy"]["files"] == ["realisticeval"]


def test_makefile_exposes_documented_entrypoints() -> None:
    makefile = (PROJECT_ROOT / "Makefile").read_text(encoding="utf-8")
    targets = set(re.findall(r"^([a-zA-Z0-9_-]+):", makefile, flags=re.MULTILINE))

    assert {
        "install",
        "test",
        "lint",
        "run-api",
        "run-dashboard",
        "run-demo",
        "export-results",
    }.issubset(targets)

    assert "uvicorn realisticeval.app.api.main:app" in makefile
    assert "streamlit run realisticeval/app/dashboard/main.py" in makefile


def test_github_actions_runs_fresh_clone_quality_gate() -> None:
    workflow = yaml.safe_load(
        (PROJECT_ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    )

    steps = workflow["jobs"]["test"]["steps"]
    run_commands = [step["run"] for step in steps if "run" in step]

    assert 'python -m pip install -e ".[dev]"' in run_commands
    assert "ruff check ." in run_commands
    assert "ruff format --check ." in run_commands
    assert "mypy" in run_commands
    assert "pytest --cov=realisticeval" in run_commands
