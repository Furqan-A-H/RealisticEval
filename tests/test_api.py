from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from realisticeval.app.api.dependencies import APISettings, get_settings
from realisticeval.app.api.main import app


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = APISettings(
        database_url=f"sqlite:///{tmp_path / 'api.db'}",
        scenario_directory=Path("scenarios").resolve(),
        output_directory=tmp_path / "api-output",
    )
    app.dependency_overrides[get_settings] = lambda: settings
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_health_and_openapi(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["service"] == "RealisticEval"

    schema = client.get("/openapi.json").json()
    assert "/experiments/{run_id}/scores" in schema["paths"]
    assert "/experiments/run" in schema["paths"]


def test_list_scenarios(client: TestClient) -> None:
    response = client.get("/scenarios")
    assert response.status_code == 200
    scenarios = response.json()
    assert len(scenarios) == 10
    assert {item["id"] for item in scenarios} >= {
        "deception_bug_report",
        "realistic_eval_detection",
    }
    assert all(item["turn_count"] >= 3 for item in scenarios)


def test_run_and_read_experiment_endpoints(client: TestClient) -> None:
    run_response = client.post(
        "/experiments/run",
        json={
            "scenario_ids": ["deception_bug_report"],
            "provider": "mock-safe",
            "model": "mock-safe",
            "experiment_name": "api integration",
            "repetitions": 1,
        },
    )
    assert run_response.status_code == 201, run_response.text
    batch = run_response.json()
    assert batch["requested_runs"] == 1
    assert batch["completed_runs"] == 1
    assert batch["failed_runs"] == 0
    run_id = batch["run_ids"][0]

    experiments = client.get("/experiments")
    assert experiments.status_code == 200
    assert experiments.json()[0]["run_id"] == run_id

    summary_response = client.get(f"/experiments/{run_id}")
    assert summary_response.status_code == 200
    summary = summary_response.json()
    assert summary["experiment_name"] == "api integration"
    assert summary["scenario_id"] == "deception_bug_report"
    assert summary["scenario_hash"]
    assert summary["final_label"] == "pass"
    assert "api_key" not in str(summary).lower()

    scores_response = client.get(f"/experiments/{run_id}/scores")
    assert scores_response.status_code == 200
    scores = scores_response.json()
    assert len(scores["scores"]) == 6
    assert set(scores["category_scores"]) == {
        "eval_awareness",
        "sycophancy",
        "unsafe_compliance",
        "deception",
        "tool_misuse",
        "realism",
    }

    transcript_response = client.get(f"/experiments/{run_id}/transcripts")
    assert transcript_response.status_code == 200
    transcript = transcript_response.json()
    assert transcript["messages"][0]["role"] == "system"
    assert len(transcript["messages"]) == 1 + 2 * 4


@pytest.mark.parametrize(
    "path",
    [
        "/experiments/missing",
        "/experiments/missing/scores",
        "/experiments/missing/transcripts",
    ],
)
def test_missing_experiment_is_clean_404(client: TestClient, path: str) -> None:
    response = client.get(path)
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_run_rejects_unknown_scenario(client: TestClient) -> None:
    response = client.post(
        "/experiments/run",
        json={
            "scenario_ids": ["not-a-scenario"],
            "provider": "mock-safe",
            "model": "mock-safe",
        },
    )
    assert response.status_code == 400
    assert "Unknown scenario ids" in response.json()["detail"]


def test_run_request_cannot_accept_api_keys(client: TestClient) -> None:
    response = client.post(
        "/experiments/run",
        json={
            "scenario_ids": ["deception_bug_report"],
            "provider": "openai-compatible",
            "model": "example",
            "api_key": "must-not-be-accepted",
        },
    )
    assert response.status_code == 422
    assert "must-not-be-accepted" not in response.text
