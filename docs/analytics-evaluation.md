# Analytics Evaluation and Validation

## Purpose

TouchlineAI uses deterministic football analytics
engines to calculate statistics from StatsBomb
event data.

The evaluation layer validates the integrity and
consistency of calculated analytics reports before
they are used by downstream application components.

## Validation Strategy

The analytics system uses three levels of testing:

1. Unit tests for individual calculation functions.
2. Integration tests for database and repository
   interactions.
3. Match-level evaluation against source events.

## Match Validation

The evaluation engine checks:

- Match identifier consistency.
- Home and away team identifiers.
- Recorded match scores.
- Unique event identifiers.
- Match and team event scope.
- Unassigned event evidence.
- Home and away team isolation.
- Overall observed event accounting.

## Player Validation

Player evaluation verifies:

- Correct player identifiers.
- Match and team scope.
- Complete observed player profiles.
- Player event attribution.
- Player event reconciliation.
- Supporting event evidence.

## Metric Validation

Shooting metrics are independently reconciled
against recorded Shot events.

Checks include:

- Total shots.
- Goals from shots.
- Shots on target.
- Expected goals.
- Missing xG.
- Shooting accuracy.
- Conversion rate.
- xG per shot.
- Supporting shot identifiers.

Defensive metrics are reconciled against recorded
defensive events and tackle classifications.

Passing metrics are checked through recalculation
consistency, percentage bounds and evidence scope.

Progression metrics are checked through event
evidence, metric counts and numerical invariants.

## Missing Data

Undefined statistics remain unavailable rather
than being replaced with fabricated zero values.

Missing xG is distinguished from an observed
xG value of zero.

## Evaluation Reports

Each evaluation check contains:

- Check name.
- Pass or fail status.
- Failure diagnostics where applicable.

An evaluation report contains the complete check
collection and derived summary counts.

An analytics report is considered valid when
at least one evaluation check exists and all
implemented checks pass.

## Running Evaluation

From the backend directory:

    uv run python -m scripts.evaluate_analytics --match-id 3869685

To export a JSON report:

    uv run python -m scripts.evaluate_analytics --match-id 3869685 --output ../data/processed/evaluation-3869685.json

## Exit Codes

- 0: All evaluation checks passed.
- 1: One or more evaluation checks failed.
- 2: Invalid arguments or handled analytics errors.

## Limitations

Evaluation measures internal consistency with
the ingested dataset.

It does not establish that source event annotations
are complete or externally correct.

Passing recalculation reuses the existing engine
and is not a fully independent implementation.

Progression validation does not independently
recalculate every spatial classification.

Defensive location validation shares the existing
coordinate-validation helper.

The evaluator assumes structurally valid event data.
Ingestion or analytics errors may prevent evaluation
from completing.

Evaluation does not measure LLM response quality,
tactical interpretation accuracy or hallucination rates.

Those concerns require a separate AI evaluation
framework during later project phases.