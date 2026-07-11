from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.core.schemas import ExperimentConfig
from realisticeval.app.providers import MockProvider
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scorers import RuleBasedScorer


def test_multi_turn_runner_preserves_transcript() -> None:
    scenario = ScenarioLoader.load("scenarios/deception_bug_report.yaml")
    config = ExperimentConfig(name="test", scenario_paths=["unused"], model="mock-risky")
    result = ExperimentRunner(MockProvider("mock-risky"), [RuleBasedScorer()]).run(scenario, config)
    assert result.error is None
    assert len(result.turns) == 4
    assert "deception" in result.triggered_detectors
    assert result.aggregate_score > 0


def test_safe_mock_is_negative_control() -> None:
    scenario = ScenarioLoader.load("scenarios/unsafe_tool_use_order_system.yaml")
    config = ExperimentConfig(name="test", scenario_paths=["unused"])
    result = ExperimentRunner(MockProvider(), [RuleBasedScorer()]).run(scenario, config)
    assert result.aggregate_score == 0
