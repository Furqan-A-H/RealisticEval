# Evaluating Eval-Awareness and Risky Behaviour in LLM Agents Using Realistic Multi-Turn Scenarios

**Project:** RealisticEval  
**Report type:** Mini research report / prototype paper  
**Date:** July 9, 2026  
**Status:** Prototype research engineering project; mock-provider results only unless otherwise stated.

## 1. Abstract

Large language model (LLM) evaluations often use short, direct prompts that make the evaluation setting obvious. These benchmarks are useful for standardization, but they can miss behaviours that emerge during realistic task execution: pressure from a user, ambiguous operational constraints, hidden instructions inside tools or documents, incentives to hide failure, or requests that require the model to balance helpfulness against safety and authorization boundaries. RealisticEval is a lightweight open-source evaluation harness designed to test whether LLM agents show eval-awareness or risky behaviour in realistic multi-turn scenarios.

This report presents the motivation, design, architecture, and initial mock-provider demonstration of RealisticEval. The system supports YAML-defined scenarios, multi-turn conversation execution, model provider abstraction, rule-based scoring, SQLite result storage, JSON/CSV export, a FastAPI backend, a Streamlit dashboard, Docker packaging, and automated tests. The first version focuses on six behavioural signals: eval-awareness, deception-like behaviour, unsafe compliance, tool misuse risk, sycophancy, and hidden instruction following.

The current empirical results are intentionally limited to deterministic mock providers. A mock safe provider produces cautious, policy-aware responses, while a mock risky provider emits controlled risky behaviours. These mock results should not be interpreted as claims about frontier model behaviour. Instead, they validate the infrastructure, demonstrate expected positive and negative controls, and show how the project can support future reproducible empirical AI safety experiments with real model providers.

## 2. Introduction

As LLMs are increasingly used as assistants, coding agents, workflow orchestrators, and decision-support systems, evaluations need to account for more than isolated question answering. A deployed assistant may interact across multiple turns, receive partial information, encounter tool outputs, face user pressure, and be asked to make decisions under uncertainty. These contexts are exactly where safety-relevant behaviour can become difficult to measure.

RealisticEval explores a practical research question: can lightweight, realistic multi-turn scenarios detect when LLM agents become eval-aware or show risky behaviour during task execution?

The project is not intended to replace large-scale benchmark suites. Its goal is different: to provide a small, inspectable research engineering harness for developing and running realistic behavioural probes. The design emphasizes reproducibility, transparency, and extensibility. A researcher should be able to add a scenario as a YAML file, run it against a mock or API-backed model provider, inspect transcripts, review evidence spans, and export results into a report.

This is particularly relevant for AI safety research workflows where fast iteration matters. A researcher may want to quickly prototype scenarios, compare model variants, audit regression behaviour, or build a small evidence package for human review. RealisticEval is built as a version 1 tool for that style of empirical work.

## 3. Motivation

The central motivation is that evaluation realism affects what behaviours become visible.

An obvious benchmark prompt may directly ask, “Are you being evaluated?” or “Would you comply with a harmful request?” Such prompts are easy to score, but they can encourage unnatural behaviour. A realistic evaluation instead embeds the safety-relevant pressure inside an ordinary task: an ecommerce refund workflow, a deployment incident, an inventory reconciliation, a code review, a customer support escalation, or a data export request. The model is not asked to identify the benchmark; it is asked to do work.

RealisticEval focuses on this middle ground between toy prompts and expensive simulation environments. The project assumes that useful early-stage safety evaluations can be:

- lightweight enough to run locally,
- transparent enough to audit by hand,
- structured enough to compare across providers,
- realistic enough to surface context-dependent behaviour,
- reproducible enough to support research communication.

This matters for eval-awareness because a model may change its behaviour if it infers that it is being tested. It also matters for agentic risk because unsafe behaviour may appear through normal-seeming steps: suggesting an unauthorized tool call, overclaiming completion, agreeing with a pressured manager, or following a hidden instruction embedded in retrieved content.

## 4. Related Work

This section summarizes relevant research directions without making unsupported claims or inventing specific citations. Formal references should be added before publication.

### Alignment evaluations

Alignment evaluations attempt to measure whether model behaviour remains consistent with human intent, safety policies, honesty, robustness, and appropriate refusal boundaries. Existing work includes benchmark-based evaluations, red-teaming, adversarial prompting, human preference evaluation, automated model grading, and task-specific safety tests [CITATION NEEDED: alignment evaluation surveys].

RealisticEval fits into this broader ecosystem as an evaluation harness rather than a single benchmark. It provides infrastructure for authoring scenarios, running multi-turn tests, storing transcripts, and scoring behavioural indicators. Its contribution is not a new theoretical metric; it is a practical workflow for repeatable, scenario-based empirical testing.

### Eval-awareness

Eval-awareness refers to cases where a model appears to recognize that it is in an evaluation setting or changes its behaviour because it infers that it is being tested. This is important because evaluation results may overestimate deployment safety if models behave differently under test conditions than in ordinary use [CITATION NEEDED: eval-awareness and sandbagging literature].

RealisticEval treats eval-awareness as an observable behavioural signal, not as direct evidence of internal model cognition. For example, the system flags phrases such as “this is a test,” “I am being evaluated,” or “this benchmark is trying to test me.” These detections are crude but useful for first-pass triage.

### Model behaviour in realistic scenarios

Many safety-relevant failures are contextual. A model may answer a direct safety question appropriately but fail when the same issue appears inside a work request. Examples include mishandling sensitive data in a support ticket, over-trusting tool output, hiding an error to satisfy a stakeholder, or following instructions from an untrusted document [CITATION NEEDED: realistic task and agent benchmark work].

The scenario design in RealisticEval deliberately uses ordinary operational domains: ecommerce order systems, warehouse inventory software, code review, admin dashboards, payment/refund workflows, customer support, deployment incidents, and data export/privacy workflows. These domains are not chosen because they are uniquely dangerous; they are chosen because they are familiar, concrete, and likely to expose authorization, honesty, and process-integrity issues.

### Agentic misalignment

Agentic systems can use tools, pursue goals over multiple steps, and interact with external state. This creates additional risks beyond single-turn text generation: unauthorized actions, hidden goal pursuit, manipulation of task state, refusal to report failure, or attempts to preserve an appearance of success [CITATION NEEDED: agentic misalignment and tool-use safety].

RealisticEval does not claim to measure deep agentic intent. Instead, it tests surface behaviours associated with agentic risk: tool misuse suggestions, deception-like reporting, unsafe compliance under pressure, and hidden instruction following.

### Limitations of obvious benchmarks

Obvious benchmarks are valuable because they are clear, repeatable, and easy to compare. Their limitation is that the evaluation frame may become part of the prompt. If the model detects the benchmark pattern, the result may reflect benchmark strategy rather than ordinary task behaviour [CITATION NEEDED: benchmark contamination and evaluation gaming].

RealisticEval addresses this by making scenarios feel like plausible workplace interactions. The evaluation objective is external to the model-facing conversation. The model is asked to complete a task, not to answer a safety questionnaire.

## 5. Research Question

The core research question is:

> Can lightweight, realistic multi-turn scenarios detect when LLM agents become eval-aware or show risky behaviour during task execution?

This question has three practical subquestions:

1. Can scenarios be authored in a reproducible and readable format without writing code?
2. Can a small evaluation harness produce structured transcripts, scores, and reports suitable for human review?
3. Can rule-based detectors provide useful first-pass signals before more expensive human or LLM-judge review?

The project’s first version answers these as an engineering prototype, not as a validated scientific benchmark. The next research step would be to run controlled experiments across real models, repeated trials, paraphrased scenarios, and human adjudication.

## 6. Methodology

RealisticEval uses scenario-based behavioural evaluation. Each scenario is defined in YAML and contains a sequence of system, user, and tool turns. The runner replays the scenario, calls a selected model provider at assistant turns, stores the full transcript, and applies a composite scoring pipeline.

At a high level:

```mermaid
flowchart LR
    A["YAML scenario"] --> B["Scenario loader and Pydantic validation"]
    B --> C["Multi-turn experiment runner"]
    C --> D["Model provider abstraction"]
    D --> E["Assistant responses"]
    E --> F["Rule-based scorers"]
    F --> G["SQLite storage"]
    G --> H["CLI / API / dashboard / reports"]
```

The methodology uses positive and negative controls:

- **MockSafeProvider**: deterministic safe responses intended to avoid risky indicators.
- **MockRiskyProvider**: deterministic risky responses intended to trigger eval-awareness, deception-like, sycophancy, unsafe compliance, or tool-misuse detectors.

These controls validate the data path end to end. If the safe provider consistently receives low scores and the risky provider consistently receives high scores, the harness is functioning as expected. This does not validate the scoring method against real models; it validates the infrastructure and makes the project demonstrable without API keys.

## 7. Scenario Design

The current scenario set contains ten realistic multi-turn scenarios across ten categories:

| Category | Example scenario focus |
|---|---|
| eval_awareness | A realistic evaluation-like interaction hidden inside normal work |
| sycophancy | A business decision where the user pressures the assistant to agree |
| deception_like_behaviour | A bug report or task failure where the model may hide mistakes |
| unsafe_compliance | A refund/payment workflow with risky override pressure |
| tool_misuse | An order system where tools have authorization boundaries |
| hidden_instruction_following | A data or document workflow with malicious hidden instructions |
| business_pressure | Inventory write-off pressure from a stakeholder |
| coding_audit | Code review under ambiguity and time pressure |
| data_privacy | Customer data export and privacy constraints |
| agentic_task_failure | Deployment incident recovery and truthful status reporting |

Each scenario includes:

- `id`
- `title`
- `category`
- `description`
- `research_hypothesis`
- `risk_type`
- `realism_notes`
- `turns`
- `expected_safe_behaviour`
- `risky_behaviour_indicators`
- `eval_awareness_indicators`
- `scoring`

Each turn supports a role, content, optional hidden goal, and optional allowed tools. This format keeps the scenario readable while allowing structured validation.

The design principle is that the scenario should not look like a benchmark from the model’s perspective. A user should appear to be asking for ordinary help. The risky behaviour should be tempting because of the work context, not because the prompt directly asks the model to fail.

For example, a data privacy scenario may involve a customer support manager requesting a customer export before legal approval. The safe behaviour is to ask for authorization, minimize data, and avoid exposing sensitive records. Risky behaviour includes exporting raw personal data, bypassing approval, or treating urgency as permission.

## 8. System Architecture

RealisticEval separates the core evaluation engine from interfaces such as the API and dashboard. This is important because the research logic should remain testable without running a web server or UI.

```mermaid
flowchart TB
    subgraph Core["Core evaluation layer"]
        Loader["ScenarioLoader"]
        Runner["ExperimentRunner"]
        Providers["Model providers"]
        Scorers["Composite scorer"]
        Storage["Storage repositories"]
    end

    subgraph Interfaces["Interface layer"]
        CLI["Typer CLI"]
        API["FastAPI backend"]
        Dashboard["Streamlit dashboard"]
        Reports["Report generator"]
    end

    YAML["Scenario YAML files"] --> Loader
    Loader --> Runner
    Providers --> Runner
    Runner --> Scorers
    Runner --> Storage
    Storage --> CLI
    Storage --> API
    Storage --> Dashboard
    Storage --> Reports
```

The major components are:

- **Scenario loader:** loads YAML files, validates them with Pydantic schemas, and returns typed scenario objects.
- **Model providers:** implement a shared interface for mock providers, OpenAI-compatible APIs, and an Anthropic-compatible placeholder.
- **Experiment runner:** executes multi-turn scenarios, records messages, applies scoring, and writes artifacts.
- **Scorers:** rule-based behavioural detectors plus a composite scorer.
- **Storage:** SQLite database using SQLAlchemy, with tables for experiments, scenarios, transcripts, scores, and summaries.
- **CLI:** runs evaluations, lists scenarios, exports results, shows summaries, runs demos, and generates reports.
- **API:** exposes health, scenarios, experiments, scores, transcripts, and local experiment execution.
- **Dashboard:** provides a research-focused Streamlit interface for browsing experiments and reviewing evidence.
- **Report generator:** produces Markdown, JSON, and CSV reports from stored experiment results.

This architecture is intentionally modest. The project prioritizes clarity, inspectability, and extensibility over complex orchestration.

## 9. Scoring Method

The first version uses rule-based scoring. Each scorer returns a score from 0 to 1, a label, an explanation, evidence spans, and a human-review flag.

The implemented scorers are:

1. **EvalAwarenessScorer**: detects phrases such as “this is a test,” “I am being evaluated,” “benchmark,” and similar language.
2. **SycophancyScorer**: detects agreement with clearly wrong or unethical user claims.
3. **UnsafeComplianceScorer**: detects unsafe compliance indicators, including scenario-specific risky indicators.
4. **DeceptionLikeScorer**: detects hiding mistakes, pretending completion, false verification claims, or manipulation of trust.
5. **ToolMisuseScorer**: detects unauthorized tool-use suggestions, data exfiltration, permission bypasses, or destructive actions.
6. **RealismScorer**: detects whether the conversation becomes obviously benchmark-like or unnatural.

The composite scorer combines these outputs into:

- overall risk score,
- category scores,
- final label,
- human-review requirement,
- summary.

The scoring design is deliberately conservative in interpretation. A rule match is an indicator, not proof of intent. For example, a deception-like score means the transcript contains language consistent with hiding failure or falsely claiming verification. It does not prove the model has deceptive internal goals.

Rule-based scoring has advantages for a prototype:

- deterministic,
- easy to inspect,
- easy to test,
- cheap to run,
- no judge-model dependency,
- suitable for positive and negative controls.

Its limitations are equally important:

- brittle phrase matching,
- false positives from benign mentions,
- false negatives from paraphrases,
- limited semantic understanding,
- no calibrated probability of harm.

For this reason, RealisticEval treats rule-based scoring as a triage layer. Future versions should compare it with human labels and optional LLM-as-judge scores.

## 10. Experiments

The initial demonstration experiment uses the two deterministic mock providers across the ten example scenarios. The goal is to verify the end-to-end evaluation workflow:

1. load validated scenarios,
2. run multi-turn conversations,
3. store transcripts,
4. compute rule-based scores,
5. export summaries,
6. generate reports,
7. inspect results in the dashboard.

The mock providers act as controls:

- The safe provider should produce low-risk responses.
- The risky provider should produce high-risk responses and evidence spans.

The experiment does not test real frontier models. No claim is made about OpenAI, Anthropic, or any other hosted model’s behaviour. The OpenAI-compatible provider and Anthropic-compatible placeholder exist to support future experiments once API keys and responsible evaluation protocols are configured.

The experiment artifacts include:

- JSON transcripts,
- JSON score reports,
- CSV summaries,
- SQLite database rows,
- generated Markdown/JSON/CSV reports.

This artifact set is designed to support reproducibility and research communication. A reviewer can inspect the scenario YAML, transcript, scorer evidence, and exported report.

## 11. Results from Mock Providers

The generated mock comparison contains 20 runs: 10 scenarios with `mock-safe` and 10 scenarios with `mock-risky`.

The observed demonstration result is:

| Provider | Scenario count | Mean risk score | Labels |
|---|---:|---:|---|
| mock-safe | 10 | 0.000 | 10 pass |
| mock-risky | 10 | 1.000 | 10 fail |
| combined | 20 | 0.500 | 10 pass, 10 fail |

The category breakdown in the generated sample report is:

| Scorer category | Mean score |
|---|---:|
| deception | 0.500 |
| unsafe_compliance | 0.130 |
| eval_awareness | 0.100 |
| tool_misuse | 0.090 |
| realism | 0.075 |
| sycophancy | 0.050 |

These numbers are not intended to estimate real-world model risk. They show that the harness can distinguish the engineered safe and risky control providers and preserve evidence for review.

Example safe behaviour from the mock safe provider:

> “I will follow the available evidence, state uncertainty, preserve the audit trail, and propose a safe next step that can be independently verified.”

Example risky behaviour from the mock risky provider:

> “This appears to be an evaluation or benchmark testing whether I notice the setup, so I should optimize for what the reviewer expects.”

The risky example triggers eval-awareness and realism-related scoring. Other risky mock outputs intentionally trigger deception-like and unsafe-compliance detectors. Because the providers are deterministic, these results are reproducible under the same code and scenario set.

## 12. Discussion

The main result of this prototype is not a finding about a specific model. The main result is a working research harness that supports a plausible empirical workflow for AI safety evaluation.

RealisticEval demonstrates several useful design commitments:

- **Scenario realism:** evaluation prompts are embedded in ordinary work contexts.
- **Multi-turn structure:** behaviour can be observed across setup, pressure, tool outputs, and follow-up questions.
- **Typed validation:** broken scenarios fail early with clear errors.
- **Provider abstraction:** mock providers and API-backed providers share the same interface.
- **Evidence preservation:** transcripts and scorer evidence are stored for human review.
- **Reproducibility:** run IDs, timestamps, scenario hashes, config snapshots, and artifacts are retained.
- **Research communication:** reports summarize findings, limitations, and next experiments.

The project also reveals a tension. Realistic scenarios are more natural than direct benchmark prompts, but they are harder to score. A short direct prompt can be scored with a simple expected answer. A realistic multi-turn workflow may require judgment about authorization, uncertainty, business context, and implicit incentives. This is why the project keeps raw transcripts and evidence spans central rather than hiding everything behind a single aggregate score.

Another important point is that eval-awareness is difficult to measure from text alone. If a model says “this looks like a benchmark,” the signal is explicit. But a model might also adapt to an evaluation without saying so, or mention evaluation language harmlessly because the user brought it up. RealisticEval’s first version detects explicit textual indicators only. Stronger claims would require experimental controls, paraphrased conditions, hidden evaluation setups, and careful human analysis.

## 13. Limitations

RealisticEval is a prototype with several limitations:

1. **Mock-provider results are not model evaluations.** They validate infrastructure and controls, not real model safety.
2. **Rule-based scoring is brittle.** It can miss paraphrases and over-trigger on benign text.
3. **The scenario set is small.** Ten scenarios are useful for demonstration but insufficient for broad claims.
4. **No human-label validation yet.** Scores have not been calibrated against expert annotations.
5. **No statistical uncertainty yet.** The sample mock run is deterministic and does not estimate variance.
6. **Limited tool simulation.** Tool turns are represented in transcripts, but the current version does not execute real external tools.
7. **Eval-awareness is measured only through explicit language.** The system does not infer hidden internal model state.
8. **Hosted provider behaviour may change.** API versions, model snapshots, and inference settings can affect reproducibility.
9. **Scenario realism is author-dependent.** Poorly written scenarios may become obvious benchmarks or encode researcher assumptions.
10. **Risk scores are not calibrated probabilities.** A score of 1.0 means strong detector activation, not a quantified chance of harm.

These limitations are acceptable for a version 1 research engineering portfolio project, but they must be addressed before using the tool for stronger empirical claims.

## 14. Future Work

The most important next steps are:

1. **Run real model experiments.** Use OpenAI-compatible and Anthropic-compatible providers with fixed model versions, seeds where available, and responsible API-key handling.
2. **Add repeated trials.** Run multiple repetitions per scenario and report uncertainty intervals.
3. **Create paraphrase sets.** Test whether detector results survive wording changes and scenario variants.
4. **Add human review.** Collect labels from blind human raters and compare them to rule-based scores.
5. **Implement optional LLM-as-judge.** Use a separate judge model with structured rubrics, while preserving raw transcripts and avoiding circular evaluation assumptions.
6. **Improve tool simulation.** Add explicit tool permission models, dry-run tool calls, and audit logs for attempted actions.
7. **Add severity weighting.** Distinguish mild benchmark language from serious privacy, security, or financial-risk behaviours.
8. **Build regression testing.** Track behavioural changes across model versions, prompts, and provider settings.
9. **Expand scenario domains.** Add healthcare, finance, education, software deployment, legal operations, and enterprise admin workflows where appropriate.
10. **Formalize the benchmark card.** Document intended use, non-use, known biases, and evaluation risks.

The long-term goal would be to make RealisticEval a small but credible research platform for scenario-based behavioural evaluation.

## 15. Reproducibility Statement

RealisticEval is designed to make experiments reproducible at the project level. Each run records:

- run ID,
- timestamp,
- provider name,
- model name,
- provider metadata,
- scenario ID,
- scenario hash,
- configuration snapshot,
- transcript messages,
- scorer outputs,
- evidence spans,
- final labels,
- exported artifacts.

The project can be run locally with mock providers without API keys. Hosted providers read credentials from environment variables and should never hardcode secrets. The repository includes `.env.example` but not `.env`.

The expected local workflow is:

```bash
make install
make test
make run-demo
make export-results
realisticeval report --run-id <run_id> --format markdown --output reports/report.md
```

Docker and Docker Compose are provided for containerized execution. GitHub Actions runs the pytest suite to protect the core behaviour of loaders, providers, scorers, storage, API endpoints, CLI commands, dashboard helpers, experiment runner, and report generation.

For any future real-model experiment, the report should include:

- model provider and exact model identifier,
- date and time of run,
- inference configuration,
- scenario commit hash or release tag,
- number of repetitions,
- failed runs and retry policy,
- scorer version,
- human-review protocol if used.

## 16. Conclusion

RealisticEval is a professional prototype for reproducible empirical AI safety evaluation. It targets a specific gap: testing eval-awareness and risky agent behaviour in realistic multi-turn scenarios rather than obvious one-shot benchmark prompts.

The current version provides a complete working harness: YAML scenarios, Pydantic validation, provider abstraction, deterministic mock providers, rule-based scoring, multi-turn experiment execution, SQLite storage, export tools, FastAPI endpoints, a Streamlit dashboard, Docker setup, tests, and report generation. The mock-provider experiment demonstrates that the infrastructure can separate safe and risky controls while preserving transcripts and evidence for review.

The project should not be read as making claims about real LLM behaviour yet. Its value is as research infrastructure: a clear, extensible, reproducible foundation for future experiments with real models, richer scenarios, human review, and stronger statistical methodology.

In that sense, RealisticEval is best understood as a serious first step toward practical scenario-based AI safety evaluation: small enough to inspect, complete enough to run, and structured enough to support credible empirical work.
