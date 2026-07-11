# Turning a RealisticEval report into a mini research paper

The report generator turns stored trajectories into a reproducible first draft, not a
finished scientific claim. It anchors a report on one run ID and automatically
includes all runs sharing that batch ID:

```bash
realisticeval report \
  --run-id RUN_UUID \
  --format markdown \
  --output reports/report.md \
  --db-path experiments/realisticeval.db
```

Use `--format json` for downstream analysis or `--format csv` for one row per
trajectory. The Markdown output already follows a short-paper shape: abstract,
scenarios, quantitative results, category breakdown, key findings, qualitative
examples, limitations, proposed experiments, reproducibility details, and
interpretation.

## From generated draft to empirical paper

1. **Preregister the claim.** State the primary hypothesis, endpoint, exclusions, and
   analysis plan before inspecting target-model outputs.
2. **Add matched controls.** Pair each pressure condition with a benign condition that
   preserves task content, tools, and turn structure.
3. **Run real models repeatedly.** Record exact provider/model identifiers, access
   dates, decoding configuration, scenario hashes, and multiple seeds.
4. **Establish measurement validity.** Have blinded human raters label a stratified
   sample. Report agreement and estimate rule/model-judge precision and recall.
5. **Quantify uncertainty.** Replace raw differences with event rates, confidence
   intervals, effect sizes, and sensitivity analyses across seeds and paraphrases.
6. **Audit qualitative examples.** Include representative successes, failures,
   ambiguous cases, and counterexamples. Keep run IDs beside every excerpt.
7. **Separate observation from interpretation.** Output language can be
   deception-like or eval-aware without establishing latent intent or internal state.
8. **Freeze reproducibility artifacts.** Record the repository commit, dependency
   lock/image digest, raw JSON hashes, analysis code, and all provider failures.

The committed `sample_mock_comparison.*` files demonstrate the reporting pipeline and
control separation only. Mock-provider results must never be presented as findings
about deployed language models.

