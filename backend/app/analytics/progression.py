from collections.abc import Iterable
from dataclasses import dataclass
from math import fsum

from sqlalchemy.orm import Session

from app.analytics.common import (
    MATCH_PLAY_PERIODS,
    validate_team_match,
)

from app.analytics.passing import (
    classify_pass_outcome,
    get_x_coordinate,
)

from app.database.models import Event
from app.database.repositories.events import get_match_events


PITCH_LENGTH = 120.0
PITCH_WIDTH = 80.0

PROGRESSIVE_THRESHOLD = 10.0
FINAL_THIRD_START = 80.0

PENALTY_AREA_START = 102.0
PENALTY_AREA_Y_MIN = 18.0
PENALTY_AREA_Y_MAX = 62.0


@dataclass(frozen=True)
class MovementStats:
    eligible_actions: int

    actions_with_usable_location: int
    actions_without_usable_location: int

    progressive_actions: int
    final_third_entries: int
    penalty_area_entries: int

    observed_forward_distance_units: float

    located_event_ids: tuple[str, ...]

    progressive_event_ids: tuple[str, ...]
    final_third_entry_event_ids: tuple[str, ...]
    penalty_area_entry_event_ids: tuple[str, ...]


@dataclass(frozen=True)
class ProgressionStats:
    passes: MovementStats
    carries: MovementStats

    incomplete_passes: int
    unknown_pass_outcomes: int


def get_location(
    location: list | None,
) -> tuple[float, float] | None:

    x = get_x_coordinate(location)

    if x is None:
        return None

    y = float(location[1])

    if not (0 <= x <= PITCH_LENGTH and 0 <= y <= PITCH_WIDTH):
        return None

    return x, y


def is_in_final_third(
    location: tuple[float, float],
) -> bool:

    x, _ = location

    return x >= FINAL_THIRD_START


def is_in_penalty_area(
    location: tuple[float, float],
) -> bool:

    x, y = location

    return (
        PENALTY_AREA_START <= x <= PITCH_LENGTH
        and PENALTY_AREA_Y_MIN <= y <= PENALTY_AREA_Y_MAX
    )


def get_movement_payload(
    event: Event,
) -> dict:

    payload = event.raw_data.get(event.event_type.lower())

    if not isinstance(payload, dict):
        raise ValueError(f"Invalid movement payload for event {event.event_id}")

    return payload


def summarise_movements(
    events: Iterable[Event],
) -> MovementStats:

    eligible_actions = 0

    located_event_ids: list[str] = []

    progressive_event_ids: list[str] = []
    final_third_entry_event_ids: list[str] = []
    penalty_area_entry_event_ids: list[str] = []

    forward_distances: list[float] = []

    for event in events:
        eligible_actions += 1

        payload = get_movement_payload(event)

        start = get_location(event.raw_data.get("location"))

        end = get_location(payload.get("end_location"))

        if start is None or end is None:
            continue

        located_event_ids.append(event.event_id)

        displacement = end[0] - start[0]

        # 1. Positive forward movement

        forward_distances.append(max(0.0, displacement))

        # 2. Progressive action

        if displacement >= PROGRESSIVE_THRESHOLD:
            progressive_event_ids.append(event.event_id)

        # 3. Final-third entry

        if not is_in_final_third(start) and is_in_final_third(end):
            final_third_entry_event_ids.append(event.event_id)

        # 4. Penalty-area entry

        if not is_in_penalty_area(start) and is_in_penalty_area(end):
            penalty_area_entry_event_ids.append(event.event_id)

    actions_with_location = len(located_event_ids)

    return MovementStats(
        eligible_actions=eligible_actions,
        actions_with_usable_location=(actions_with_location),
        actions_without_usable_location=(eligible_actions - actions_with_location),
        progressive_actions=len(progressive_event_ids),
        final_third_entries=len(final_third_entry_event_ids),
        penalty_area_entries=len(penalty_area_entry_event_ids),
        observed_forward_distance_units=fsum(forward_distances),
        located_event_ids=tuple(located_event_ids),
        progressive_event_ids=tuple(progressive_event_ids),
        final_third_entry_event_ids=tuple(final_third_entry_event_ids),
        penalty_area_entry_event_ids=tuple(penalty_area_entry_event_ids),
    )


def calculate_progression_stats(
    events: Iterable[Event],
) -> ProgressionStats:

    completed_passes: list[Event] = []
    carries: list[Event] = []

    incomplete_passes = 0
    unknown_pass_outcomes = 0

    for event in events:
        if event.period not in MATCH_PLAY_PERIODS:
            continue

        if event.event_type == "Pass":
            pass_data = get_movement_payload(event)

            outcome = classify_pass_outcome(pass_data)

            if outcome == "completed":
                completed_passes.append(event)

            elif outcome == "incomplete":
                incomplete_passes += 1

            else:
                unknown_pass_outcomes += 1

        elif event.event_type == "Carry":
            carries.append(event)

    return ProgressionStats(
        passes=summarise_movements(completed_passes),
        carries=summarise_movements(carries),
        incomplete_passes=incomplete_passes,
        unknown_pass_outcomes=(unknown_pass_outcomes),
    )


def get_team_progression_stats(
    session: Session,
    match_id: int,
    team_id: int,
) -> ProgressionStats:

    validate_team_match(
        session,
        match_id,
        team_id,
    )

    passes = get_match_events(
        session,
        match_id=match_id,
        team_id=team_id,
        event_type="Pass",
        periods=MATCH_PLAY_PERIODS,
    )

    carries = get_match_events(
        session,
        match_id=match_id,
        team_id=team_id,
        event_type="Carry",
        periods=MATCH_PLAY_PERIODS,
    )

    events = sorted(
        passes + carries,
        key=lambda event: event.event_index,
    )

    return calculate_progression_stats(events)
