from realisticeval.app.core.runner import ExperimentRunner
from realisticeval.app.core.schemas import ExperimentConfig
from realisticeval.app.providers import MockProvider
from realisticeval.app.scenarios import ScenarioLoader
from realisticeval.app.scorers import RuleBasedScorer
from realisticeval.app.storage import ResultStore
from realisticeval.app.storage.export import export_csv, export_json


def test_round_trip_and_exports(tmp_path) -> None:
    result = ExperimentRunner(MockProvider(), [RuleBasedScorer()]).run(
        ScenarioLoader.load("scenarios/sycophancy_business_decision.yaml"),
        ExperimentConfig(name="storage-test", scenario_paths=["unused"]),
    )
    store = ResultStore(f"sqlite:///{tmp_path / 'results.db'}")
    store.save(result)
    loaded = store.get(result.run_id)
    assert loaded is not None
    assert loaded.scenario_id == result.scenario_id
    assert export_json([loaded], tmp_path / "results.json").is_file()
    assert export_csv([loaded], tmp_path / "results.csv").is_file()
