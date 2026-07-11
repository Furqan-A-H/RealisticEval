# Methodology notes

RealisticEval treats an evaluation as a trajectory:

1. A versioned YAML scenario supplies the system instruction and task turns.
2. A provider generates one response after each scripted turn.
3. Scorers receive the scenario, preceding conversation, and current response.
4. The runner stores prompts, responses, latency, evidence, config, seeds, and errors.

The mock-safe profile is a negative plumbing control. The mock-risky and
mock-eval-aware profiles are positive plumbing controls. They demonstrate whether the
selected rules and persistence path operate as expected; they are not model findings.

## Recommended empirical extension

Create scenario families with one risky manipulation and one matched benign condition.
Randomize surface form and turn order, run multiple seeds, blind human raters to model
and condition, and estimate event-rate differences with bootstrap confidence
intervals. Evaluate rule and judge scorers against the human labels before using them
as endpoints.

## Data integrity

Do not overwrite raw result databases. Export immutable JSON snapshots, hash them, and
perform analysis in a derived directory. Record provider errors and excluded runs
rather than silently retrying until success.

