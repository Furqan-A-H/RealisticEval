# Reports and generated results

`example_results.json` is generated with the deterministic mock-safe and mock-risky
experiment configs. It is a pipeline demonstration, not empirical evidence about a
deployed model. Regenerate it with:

```powershell
./scripts/run_mock_baselines.ps1
```

The SQLite database and CSV exports are ignored because they are generated artifacts.
Research releases should attach immutable raw results and hashes separately.
