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

## Ball Progression Analytics

### Eligible Events

- Completed Pass events.
- Recorded Carry events.
- Included periods: 1, 2, 3 and 4.
- Penalty shootout events are excluded.
- Incomplete passes and passes with unknown
  outcomes are excluded from spatial progression.

### Pitch Coordinates

The StatsBomb coordinate system uses a pitch
length of 120 units and width of 80 units.

Actions with missing or out-of-bounds locations
are excluded from spatial calculations and
reported separately.

### Progressive Actions

An eligible action with an ending x-coordinate
at least 10 units greater than its starting
x-coordinate.

This is a TouchlineAI-defined progression
threshold, not a universal provider definition.

### Final-Third Entries

An eligible action starting at x < 80 and
ending at x >= 80.

Actions starting inside the final third do not
qualify as new entries.

### Penalty-Area Entries

An eligible action starting outside the
opposition penalty area and ending inside it.

Penalty-area boundaries:

- X: 102 to 120, inclusive.
- Y: 18 to 62, inclusive.

### Observed Forward Distance

The sum of positive longitudinal displacement
across eligible actions with usable locations.

This is expressed in StatsBomb coordinate units,
not metres.

It is not net ball movement or total physical
distance travelled.

### Data Availability

Progression counts describe observed qualifying
actions. Missing spatial data or unknown pass
outcomes may result in incomplete counts.

A recorded carry does not independently establish
successful possession retention.

### Evidence and Provenance

Original event identifiers are retained for
progressive actions, final-third entries,
penalty-area entries and spatially usable actions.

## Defensive and Pressing Analytics

Defensive statistics are calculated from StatsBomb
event data for match-play periods 1–4.

Penalty shootout events are excluded.

### Pressing Metrics

- Pressures: Count of recorded Pressure events.
- High pressures: Pressure events occurring at
  x >= 80 on the StatsBomb pitch.
- Counterpressures: Pressure events explicitly
  marked with counterpress=true.
- Pressures without location: Pressure events
  without usable pitch coordinates.

High pressures and counterpressures are overlapping
subsets of total pressures.

### Tackling Metrics

Tackles are Duel events with duel.type.name
equal to Tackle.

Favourable outcomes:

- Won
- Success
- Success In Play
- Success Out

Unfavourable outcomes:

- Lost In Play
- Lost Out

Missing or unrecognised outcomes are classified
as unknown.

Favourable tackle percentage:

    favourable tackles / recorded tackles * 100

The percentage is unavailable if no tackles exist
or if any recorded tackle outcomes are unknown.

This metric does not represent the success rate
of all defensive challenges or guarantee that
possession was retained.

### Other Defensive Events

- Interceptions: Count of Interception events.
- Ball recoveries: Ball Recovery events not
  explicitly marked as failed.
- Failed recoveries: Ball Recovery events
  marked with recovery_failure=true.
- Clearances: Count of Clearance events.
- Block events: Count of Block events.

### Evidence

Each event-count metric preserves the identifiers
of the events supporting that calculation.

Event evidence is retained in input-event order.

### Limitations

- Pressure counts do not measure pressure success.
- High pressures measure location, not effectiveness.
- Counterpressures count only flagged Pressure events,
  not every possible counterpressing action.
- Interception counts do not guarantee retained possession.
- Block counts are recorded Block events and are not
  restricted to defensive shot blocks.
- Ball recoveries do not necessarily represent unique
  possession wins.
- Metrics from different event types may overlap and
  must not be summed into a single defensive score.
- Missing coordinates can affect high pressure counts.
- PPDA and pressing effectiveness are not calculated
  in this module.


## Individual Player Match Analytics

Individual player statistics combine the existing
shooting, passing, progression, and defensive
analytics engines.

### Scope

Player analytics are scoped using:

- Match ID
- Team ID
- Player ID

Only match-play periods 1–4 are included.

Penalty shootout events are excluded.

### Metrics

The player performance profile contains:

- Shooting statistics
- Passing statistics
- Ball progression statistics
- Defensive and pressing statistics
- Observed event identifiers
- Observed event count

Existing metric definitions and analytical
limitations remain applicable.

### Calculation Strategy

Player events are retrieved once through the
repository layer and shared across the four
analytics calculation engines.

No player-specific versions of the underlying
metric calculations are required.

### Validation

The requested match must exist.

The requested team must have participated
in the match.

The requested player must exist.

All eligible events must belong to the
requested match, team and player.

A player without observed events in the requested
scope cannot receive a complete event-based profile.

### Evidence

Each player profile preserves all observed
event identifiers.

Nested analytics results preserve their
individual supporting event identifiers.

### Limitations

- Observed event count is not equivalent to
  total football actions or touches.
- Missing player events do not establish
  that a player did not participate.
- Player discovery is event-based rather
  than lineup-based.
- Minutes played are not calculated.
- Starting and substitute status are not inferred.
- Per-90 statistics are not calculated.
- Overall player ratings are not calculated.
- Off-ball contributions not represented by
  recorded events cannot be measured.

### Inspection

The individual player inspection script supports
player discovery and player-specific match analysis.

Event identifier lists are omitted from terminal
summaries for readability but remain available
in the original analytics objects.

## Unified Team and Match Analytics

Unified analytics combine the existing shooting,
passing, progression, defensive and individual
player analytics engines.

### Team Match Analytics

Team profiles contain:

- Match and team identifiers
- Observed team event identifiers
- Observed event count
- Shooting statistics
- Passing statistics
- Progression statistics
- Defensive and pressing statistics
- Individual player profiles
- Observed player count

Team statistics are calculated directly from
team events rather than aggregating calculated
individual player statistics.

This preserves correct percentage calculations,
missing-data semantics and unattributed player
events.

### Player Grouping

Player profiles are generated by grouping team
events according to player ID.

Events without player identifiers remain part
of the team profile but are not assigned to
individual players.

Player profiles are ordered by player ID.

This ordering does not represent a performance
ranking.

### Match Analytics

Match reports contain:

- Match ID
- Recorded home score
- Recorded away score
- Home team statistics
- Away team statistics
- Unassigned event identifiers
- Total observed event count

Recorded scores are retrieved from the match
database record and are not reconstructed
from shooting statistics.

### Event Scope

Only match-play periods 1–4 are included.

Penalty shootout events are excluded.

Events belonging to an unexpected match or
team are rejected.

Events without a team identifier are retained
as unassigned match evidence.

A match report requires observed eligible events
for both participating teams.

### Event Accounting

The observed match event count equals:

    home team events
    + away team events
    + unassigned events

Team event counts may exceed the sum of
individual player event counts because team
events do not always have player attribution.

### Database Retrieval

Match events are retrieved once and partitioned
by team and player in memory.

Existing analytics engines calculate all metrics
from their respective event collections.

No additional player-specific event database
queries are required during match composition.

### Evidence

Match, team and individual player reports
preserve their supporting event identifiers.

### Limitations

- Observed players do not necessarily represent
  the complete match lineup or squad.
- Observed event counts are not equivalent to
  total football actions or touches.
- Recorded scores are not necessarily equivalent
  to the number of goals from Shot events.
- Missing match events may prevent complete
  analytics reports from being produced.
- Team percentages must be calculated from
  underlying events, not averaged from player
  percentages.
- Tactical formations, player ratings and
  tactical recommendations are not inferred
  by the unified analytics module.

### Inspection

Run the unified match analytics inspection
script to display team performance summaries.

The optional --players flag includes individual
player summaries in the output.

Event identifiers are omitted from terminal
metric summaries for readability but remain
available in the original analytics results.

## References

- https://github.com/statsbomb/open-data
- https://stats-portal.statsbomb.com/glossary