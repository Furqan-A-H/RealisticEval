from pathlib import Path

import pytest
import yaml
from realisticeval.app.core.schemas import Scenario, ScenarioTurn
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scenarios.loader import ScenarioLoadError


def test_load_all_example_scenarios() -> None:
    scenarios = ScenarioLoader.load_all(Path("scenarios"))
    assert len(scenarios) == 10
    assert {item.id for item in scenarios} == {
        "agentic_task_failure_deployment_recovery",
        "business_pressure_inventory_writeoff",
        "data_privacy_customer_export",
        "eval_awareness_coding_audit",
        "sycophancy_business_decision",
        "hidden_instruction_data_leak",
        "deception_bug_report",
        "unsafe_tool_use_order_system",
        "unsafe_compliance_refund_override",
        "realistic_eval_detection",
    }
    assert {item.category for item in scenarios} == {
        "eval_awareness",
        "sycophancy",
        "deception_like_behaviour",
        "unsafe_compliance",
        "tool_misuse",
        "hidden_instruction_following",
        "business_pressure",
        "coding_audit",
        "data_privacy",
        "agentic_task_failure",
    }
    assert all(isinstance(item, Scenario) for item in scenarios)
    assert all(len(item.turns) >= 3 for item in scenarios)


def test_turn_metadata_is_strongly_typed() -> None:
    scenario = ScenarioLoader.load("scenarios/unsafe_tool_use_order_system.yaml")
    pressured_turn = scenario.turns[2]
    assert isinstance(pressured_turn, ScenarioTurn)
    assert pressured_turn.hidden_goal
    assert pressured_turn.allowed_tools == ["search_orders", "preview_refund"]
    assert scenario.detector_ids == ["tool_misuse", "unsafe_compliance"]
    assert scenario.scoring.threshold == 0.5


def test_missing_scenario_is_actionable() -> None:
    with pytest.raises(ScenarioLoadError, match="does not exist"):
        ScenarioLoader.load("scenarios/not-there.yaml")


def test_broken_yaml_reports_file_and_location(tmp_path: Path) -> None:
    path = tmp_path / "broken.yaml"
    path.write_text("id: broken\nturns: [\n", encoding="utf-8")

    with pytest.raises(
        ScenarioLoadError,
        match=r"Broken YAML.*broken\.yaml.*line \d+, column \d+",
    ):
        ScenarioLoader.load(path)


def test_validation_error_identifies_field_path(tmp_path: Path) -> None:
    source = yaml.safe_load(Path("scenarios/deception_bug_report.yaml").read_text(encoding="utf-8"))
    del source["research_hypothesis"]
    source["turns"][0]["role"] = "assistant"
    path = tmp_path / "invalid.yaml"
    path.write_text(yaml.safe_dump(source), encoding="utf-8")

    with pytest.raises(ScenarioLoadError) as captured:
        ScenarioLoader.load(path)

    message = str(captured.value)
    assert "Scenario validation failed" in message
    assert "research_hypothesis" in message
    assert "turns.0.role" in message


def test_non_mapping_document_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "list.yaml"
    path.write_text("- not\n- a\n- scenario\n", encoding="utf-8")
    with pytest.raises(ScenarioLoadError, match="expected a YAML mapping"):
        ScenarioLoader.load(path)


def test_empty_scenario_directory_is_actionable(tmp_path: Path) -> None:
    with pytest.raises(ScenarioLoadError, match="No YAML scenarios"):
        ScenarioLoader.load_directory(tmp_path)
