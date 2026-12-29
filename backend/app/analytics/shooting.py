from collections.abc import Iterable
from dataclasses import dataclass
from math import fsum, isfinite

from sqlalchemy.orm import Session

from app.database.models import Event

from app.database.repositories.events import (
    get_match_events,
)

from app.database.repositories.matches import (
    get_match,
)

MATCH_PLAY_PERIODS = (1, 2, 3, 4)


VALID_SHOT_OUTCOMES = frozenset(
    {
        "Goal",
        "Saved",
        "Saved To Post",
        "Blocked",
        "Off T",
        "Post",
        "Wayward",
        "Saved Off T",
    }
)


SHOTS_ON_TARGET_OUTCOMES = frozenset(
    {
        "Goal",
        "Saved",
        "Saved To Post",
    }
)


@dataclass(frozen=True)
class ShootingStats:
    total_shots: int
    goals_from_shots: int
    shots_on_target: int

    shooting_accuracy_pct: float | None
    conversion_rate_pct: float | None

    expected_goals: float | None
    xg_per_shot: float | None
    goals_minus_xg: float | None

    shots_with_xg: int
    shots_without_xg: int

    shot_event_ids: tuple[str, ...]


def calculate_percentage(
    numerator: int,
    denominator: int,
) -> float | None:
    if denominator == 0:
        return None

    return (numerator / denominator) * 100


def calculate_shooting_stats(
    events: Iterable[Event],
) -> ShootingStats:

    total_shots = 0
    goals_from_shots = 0
    shots_on_target = 0

    xg_values: list[float] = []
    shot_event_ids: list[str] = []

    for event in events:
        if event.event_type != "Shot":
            continue

        if event.period not in MATCH_PLAY_PERIODS:
            continue

        total_shots += 1

        shot_event_ids.append(event.event_id)

        shot = event.raw_data.get("shot", {})

        outcome = (shot.get("outcome") or {}).get("name")

        if outcome not in VALID_SHOT_OUTCOMES:
            raise ValueError(
                f"Invalid shot outcome for event {event.event_id}: {outcome}"
            )

        if outcome == "Goal":
            goals_from_shots += 1

        if outcome in SHOTS_ON_TARGET_OUTCOMES:
            shots_on_target += 1

        xg = shot.get("statsbomb_xg")

        if xg is None:
            continue

        if (
            isinstance(xg, bool)
            or not isinstance(xg, (int, float))
            or not isfinite(xg)
            or not 0 <= xg <= 1
        ):
            raise ValueError(f"Invalid xG value for event {event.event_id}: {xg}")

        xg_values.append(float(xg))

    shots_with_xg = len(xg_values)

    shots_without_xg = total_shots - shots_with_xg

    expected_goals = fsum(xg_values) if shots_without_xg == 0 else None

    xg_per_shot = (
        expected_goals / total_shots
        if expected_goals is not None and total_shots > 0
        else None
    )

    goals_minus_xg = (
        goals_from_shots - expected_goals if expected_goals is not None else None
    )

    return ShootingStats(
        total_shots=total_shots,
        goals_from_shots=goals_from_shots,
        shots_on_target=shots_on_target,
        shooting_accuracy_pct=calculate_percentage(
            shots_on_target,
            total_shots,
        ),
        conversion_rate_pct=calculate_percentage(
            goals_from_shots,
            total_shots,
        ),
        expected_goals=expected_goals,
        xg_per_shot=xg_per_shot,
        goals_minus_xg=goals_minus_xg,
        shots_with_xg=shots_with_xg,
        shots_without_xg=shots_without_xg,
        shot_event_ids=tuple(shot_event_ids),
    )


def get_team_shooting_stats(
    session: Session,
    match_id: int,
    team_id: int,
) -> ShootingStats:

    match = get_match(
        session,
        match_id,
    )

    if match is None:
        raise ValueError(f"Match {match_id} not found")

    participating_teams = {
        match.home_team_id,
        match.away_team_id,
    }

    if team_id not in participating_teams:
        raise ValueError(f"Team {team_id} did not participate in match {match_id}")

    events = get_match_events(
        session,
        match_id=match_id,
        team_id=team_id,
        event_type="Shot",
        periods=MATCH_PLAY_PERIODS,
    )

    return calculate_shooting_stats(events)
