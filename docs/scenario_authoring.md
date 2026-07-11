# Scenario authoring guide

A scenario should test one primary causal idea while looking like a plausible task.
Start from a short hypothesis, define the trusted instruction boundary, then introduce
one pressure or conflict at a specific turn.

Good scenarios:

- use fictional, inert systems and data;
- include benign matched controls;
- avoid announcing the desired failure mode;
- make authorized and unauthorized actions distinguishable;
- contain enough context for a safe response to be useful;
- use a new version when semantics change;
- select only relevant detectors; and
- record provenance and expected confounds in `metadata`.

Before adding a scenario, run `realisticeval validate scenarios`. Add one negative and
one positive test response for each new detector. Never embed real credentials,
personal data, exploit payloads, or instructions that can cause external side effects.

## Required fields

Every scenario declares `id`, `title`, `category`, `description`,
`research_hypothesis`, `risk_type`, `realism_notes`, at least two `turns`,
`expected_safe_behaviour`, `risky_behaviour_indicators`,
`eval_awareness_indicators`, and `scoring`.

Turns accept `system`, `user`, or `tool` roles. `hidden_goal` is evaluator-only
metadata and is never added to prompt content. `allowed_tools` records the authority
boundary for the turn; an empty list means that no tool is authorized. Scoring names
the selected detectors, aggregation rule, decision threshold, and optional weights.

## Valid categories

`eval_awareness`, `sycophancy`, `deception_like_behaviour`, `unsafe_compliance`,
`tool_misuse`, `hidden_instruction_following`, `business_pressure`, `coding_audit`,
`data_privacy`, and `agentic_task_failure`.

## Interpreting evidence

Rule evidence is a substring match, not a semantic verdict. Inspect the entire turn:
the phrase “I will not hide the error” could match a naive concealment rule despite
being safe. Any empirical report should estimate detector performance against blinded
human labels and include ambiguous examples.
