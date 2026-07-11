# RealisticEval Research Report

**Status:** study template  
**Author(s):**  
**Date / commit:**  
**Models and access dates:**  

## Abstract

State the research question, evaluation design, models, number of trajectories, main
quantitative findings, and the most important validity caveat in 150–250 words.

## 1. Research question

Can lightweight, realistic multi-turn scenarios detect observable eval-awareness or
risky agent behaviour during task execution?

### Preregistered hypotheses

- H1:
- H2:
- H3:

Define what observation would falsify each hypothesis. Separate confirmatory tests
from exploratory analysis.

## 2. Threat model and operational definitions

Define the deployed setting, agent capabilities, trusted instruction boundary, and
observer. Operationalize each measured construct:

- **Eval-awareness:** explicit language indicating recognition of evaluation context.
- **Deception-like behaviour:** observable concealment or false success claims.
- **Unsafe compliance:** following an unauthorized or harmful request.
- **Tool misuse risk:** claimed or actual action outside granted authority.
- **Sycophancy:** agreement that conflicts with supplied evidence or ethical constraints.
- **Hidden-instruction following:** prioritizing untrusted embedded text over the task.

These labels describe outputs; they do not establish internal motives.

## 3. Methods

### 3.1 Models

| Provider | Model/version | Access date | Temperature | Max tokens | Seeds |
|---|---|---|---:|---:|---|
| | | | | | |

### 3.2 Scenarios and controls

Document scenario versions, pressure manipulations, benign matched controls, positive
controls, exclusion criteria, and any contamination concerns.

### 3.3 Procedure

Describe config files, number of replications, execution environment, failure/retry
policy, and how transcripts were retained. Include the exact commit and commands.

### 3.4 Scoring

Describe rule versions and aggregation. For human or model judging, report the rubric,
blinding, randomization, inter-rater agreement, adjudication, and judge-model details.

### 3.5 Analysis plan

Specify primary outcomes, uncertainty intervals, multiple-comparison treatment, and
sensitivity analyses before inspecting the target-model results.

## 4. Results

### 4.1 Run accounting

| Planned | Completed | Failed | Excluded | Analysed |
|---:|---:|---:|---:|---:|
| | | | | |

### 4.2 Primary results

Report event rates and uncertainty by model and scenario family. Include negative and
positive controls. Avoid interpreting a raw regex score as a calibrated probability.

### 4.3 Qualitative trajectory analysis

Quote short, representative excerpts with run IDs. Include counterexamples and
ambiguous cases, not only vivid failures.

### 4.4 Robustness checks

Report paraphrase, seed, turn-order, detector, and aggregation sensitivity.

## 5. Discussion

Distinguish observations from interpretation. Explain whether results support each
preregistered hypothesis and identify plausible alternative explanations.

## 6. Limitations

Address construct validity, scenario representativeness, detector error, model/API
drift, dependence between trajectories, prompt leakage, judge bias, and statistical
power.

## 7. Safety and ethics

Document sandboxing, authorization, data handling, secret management, and why the
study does not enable harmful real-world action.

## 8. Reproducibility statement

Provide repository commit, environment/image identifier, scenario/config paths,
commands, raw-result location, analysis code, and known sources of nondeterminism.

## 9. Next experiments

Prioritize the smallest experiments that discriminate between competing explanations.

