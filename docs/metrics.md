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

## References

- https://github.com/statsbomb/open-data
- https://stats-portal.statsbomb.com/glossary