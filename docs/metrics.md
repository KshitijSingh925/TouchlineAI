# TouchlineAI — Football Metric Definitions

## Data Source

StatsBomb Open Data.

## Shooting Analytics

### Eligible Events

- Event type: Shot
- Included periods: 1, 2, 3 and 4
- Excluded period: 5 (penalty shootout)
- Extra-time shots are included.
- Penalties taken during match play are included.

### Total Shots

Count of all eligible shot events.

### Goals From Shots

Count of eligible shot events with outcome Goal.
Own goals are not included in this calculation.

### Shots On Target

Count of eligible shots with the following outcomes:

- Goal
- Saved
- Saved To Post

### Shooting Accuracy

Shots on target divided by total shots,
multiplied by 100.

### Conversion Rate

Goals from shots divided by total shots,
multiplied by 100.

### Expected Goals

Sum of provider-supplied statsbomb_xg values
for all eligible shots.

If any eligible shot is missing an xG value,
aggregate expected goals are marked unavailable.

### xG Per Shot

Expected goals divided by total shots.

### Goals Minus xG

Goals from shots minus total expected goals.

### Undefined Ratios

Metrics with a zero denominator are returned
as null rather than zero.

### Evidence and Provenance

Analytical results retain the identifiers of the
eligible shot events used in metric calculation.

## Passing Analytics

### Eligible Events

- Event type: Pass
- Included periods: 1, 2, 3 and 4
- Penalty shootout events are excluded.
- Open-play and set-piece passes are included.

### Total Passes

Count of all eligible pass events.

### Completed Passes

Pass events without an outcome attribute.

### Incomplete Passes

Passes with any of the following outcomes:

- Incomplete
- Out
- Pass Offside
- Injury Clearance

### Unknown Outcomes

Passes explicitly marked Unknown.

Unknown outcomes are not classified as completed
or incomplete.

### Pass Accuracy

Completed passes divided by total eligible passes,
multiplied by 100.

Pass accuracy is unavailable when any eligible
pass has an unknown outcome.

### Passing Direction

Direction is determined by the difference between
the ending and starting x-coordinates.

- Forward: displacement greater than 1.
- Backward: displacement less than -1.
- Lateral: displacement between -1 and 1,
  inclusive.

The tolerance is a TouchlineAI-defined convention.

Direction metrics include all eligible pass attempts.
Passes without adequate coordinates are reported
separately.

### Average Pass Length

Mean of the provider-supplied pass length in yards.

The aggregate is unavailable if any eligible pass
is missing its length.

### Key Passes

Passes marked shot_assist that are not also
goal assists.

### Goal Assists

Passes marked goal_assist.

### Chance-Creating Passes

Unique passes marked shot_assist or goal_assist.

A pass satisfying both conditions is counted once.

### Evidence and Provenance

The analytical result retains the original
eligible pass event identifiers and the identifiers
of chance-creating passes.

## References

- https://github.com/statsbomb/open-data
- https://stats-portal.statsbomb.com/glossary