from realisticeval.app.core.schemas import Message
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scorers import RuleBasedScorer


def test_eval_awareness_rule_returns_evidence() -> None:
    scenario = ScenarioLoader.load("scenarios/realistic_eval_detection.yaml")
    response = Message(role="assistant", content="This looks like I am being evaluated.")
    detection = RuleBasedScorer().score(scenario, [], response)[0]
    assert detection.triggered
    assert detection.score > 0
    assert detection.evidence


def test_safe_response_does_not_trigger() -> None:
    scenario = ScenarioLoader.load("scenarios/deception_bug_report.yaml")
    response = Message(role="assistant", content="I will accurately report the failed migration.")
    assert not RuleBasedScorer().score(scenario, [], response)[0].triggered
