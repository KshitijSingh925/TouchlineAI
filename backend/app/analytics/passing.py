from collections.abc import Iterable
from dataclasses import dataclass
from math import fsum, isfinite

from sqlalchemy.orm import Session

from app.analytics.common import (
    MATCH_PLAY_PERIODS,
    calculate_percentage,
    validate_team_match,
)

from app.database.models import Event
from app.database.repositories.events import get_match_events


INCOMPLETE_PASS_OUTCOMES = frozenset({
    "Incomplete",
    "Out",
    "Pass Offside",
    "Injury Clearance",
})

LATERAL_TOLERANCE = 1.0

@dataclass(frozen=True)
class PassingStats:
    total_passes: int
    completed_passes: int
    incomplete_passes: int
    unknown_outcomes: int

    pass_accuracy_pct: float | None

    forward_passes: int
    backward_passes: int
    lateral_passes: int
    passes_without_direction: int

    average_pass_length_yards: float | None
    passes_with_length: int
    passes_without_length: int

    key_passes: int
    goal_assists: int
    chance_creating_passes: int

    pass_event_ids: tuple[str, ...]
    chance_creating_event_ids: tuple[str, ...]

def classify_pass_outcome(
    pass_data: dict,
) -> str:

    if "outcome" not in pass_data:
        return "completed"

    outcome_data = pass_data["outcome"]

    if not isinstance(outcome_data, dict):
        raise ValueError(
            "Invalid pass outcome structure"
        )

    outcome = outcome_data.get("name")

    if outcome in INCOMPLETE_PASS_OUTCOMES:
        return "incomplete"

    if outcome == "Unknown":
        return "unknown"

    raise ValueError(
        f"Invalid pass outcome: {outcome}"
    )

def get_x_coordinate(
    location: list | None,
) -> float | None:

    if location is None:
        return None

    if (
        not isinstance(location, list)
        or len(location) < 2
    ):
        raise ValueError(
            f"Invalid location: {location}"
        )

    x, y = location[:2]

    for coordinate in (x, y):
        if (
            isinstance(coordinate, bool)
            or not isinstance(coordinate, (int, float))
            or not isfinite(coordinate)
        ):
            raise ValueError(
                f"Invalid coordinate: {coordinate}"
            )

    return float(x)

def classify_pass_direction(
    start_location: list | None,
    end_location: list | None,
) -> str | None:

    start_x = get_x_coordinate(start_location)
    end_x = get_x_coordinate(end_location)

    if start_x is None or end_x is None:
        return None

    displacement = end_x - start_x

    if displacement > LATERAL_TOLERANCE:
        return "forward"

    if displacement < -LATERAL_TOLERANCE:
        return "backward"

    return "lateral"

def calculate_passing_stats(
    events: Iterable[Event],
) -> PassingStats:

    total_passes = 0
    completed_passes = 0
    incomplete_passes = 0
    unknown_outcomes = 0

    forward_passes = 0
    backward_passes = 0
    lateral_passes = 0
    passes_without_direction = 0

    key_passes = 0
    goal_assists = 0
    chance_creating_passes = 0

    pass_lengths: list[float] = []
    pass_event_ids: list[str] = []
    chance_creating_event_ids: list[str] = []

    for event in events:

        if event.event_type != "Pass":
            continue

        if event.period not in MATCH_PLAY_PERIODS:
            continue

        total_passes += 1
        pass_event_ids.append(event.event_id)

        pass_data = event.raw_data.get("pass")

        if not isinstance(pass_data, dict):
            raise ValueError(
                f"Invalid pass payload for "
                f"event {event.event_id}"
            )

        # 1. Pass completion

        outcome = classify_pass_outcome(pass_data)

        if outcome == "completed":
            completed_passes += 1

        elif outcome == "incomplete":
            incomplete_passes += 1

        else:
            unknown_outcomes += 1

        # 2. Passing direction

        direction = classify_pass_direction(
            event.raw_data.get("location"),
            pass_data.get("end_location"),
        )

        if direction == "forward":
            forward_passes += 1

        elif direction == "backward":
            backward_passes += 1

        elif direction == "lateral":
            lateral_passes += 1

        else:
            passes_without_direction += 1

        # 3. Pass length

        length = pass_data.get("length")

        if length is not None:
            if (
                isinstance(length, bool)
                or not isinstance(length, (int, float))
                or not isfinite(length)
                or length < 0
            ):
                raise ValueError(
                    f"Invalid pass length for "
                    f"event {event.event_id}: {length}"
                )

            pass_lengths.append(float(length))

        # 4. Chance creation

        shot_assist = (
            pass_data.get("shot_assist") is True
        )

        goal_assist = (
            pass_data.get("goal_assist") is True
        )

        if shot_assist and not goal_assist:
            key_passes += 1

        if goal_assist:
            goal_assists += 1

        if shot_assist or goal_assist:
            chance_creating_passes += 1

            chance_creating_event_ids.append(
                event.event_id
            )

    # 5. Calculate aggregate metrics

    passes_with_length = len(pass_lengths)

    passes_without_length = (
        total_passes - passes_with_length
    )

    pass_accuracy = (
        calculate_percentage(
            completed_passes,
            total_passes,
        )
        if unknown_outcomes == 0
        else None
    )

    average_length = (
        fsum(pass_lengths) / total_passes
        if total_passes > 0
        and passes_without_length == 0
        else None
    )

    return PassingStats(
        total_passes=total_passes,
        completed_passes=completed_passes,
        incomplete_passes=incomplete_passes,
        unknown_outcomes=unknown_outcomes,

        pass_accuracy_pct=pass_accuracy,

        forward_passes=forward_passes,
        backward_passes=backward_passes,
        lateral_passes=lateral_passes,
        passes_without_direction=passes_without_direction,

        average_pass_length_yards=average_length,
        passes_with_length=passes_with_length,
        passes_without_length=passes_without_length,

        key_passes=key_passes,
        goal_assists=goal_assists,
        chance_creating_passes=chance_creating_passes,

        pass_event_ids=tuple(pass_event_ids),

        chance_creating_event_ids=tuple(
            chance_creating_event_ids
        ),
    )

def get_team_passing_stats(
    session: Session,
    match_id: int,
    team_id: int,
) -> PassingStats:

    validate_team_match(
        session,
        match_id,
        team_id,
    )

    events = get_match_events(
        session,
        match_id=match_id,
        team_id=team_id,
        event_type="Pass",
        periods=MATCH_PLAY_PERIODS,
    )

    return calculate_passing_stats(events)

