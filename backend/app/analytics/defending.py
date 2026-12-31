from collections import defaultdict
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.analytics.common import (
    MATCH_PLAY_PERIODS,
    calculate_percentage,
    validate_team_match,
)
from app.analytics.progression import (
    get_location,
    is_in_final_third,
)
from app.database.models import Event
from app.database.repositories.events import get_match_events


FAVOURABLE_TACKLE_OUTCOMES = frozenset(
    {
        "Won",
        "Success",
        "Success In Play",
        "Success Out",
    }
)

UNFAVOURABLE_TACKLE_OUTCOMES = frozenset(
    {
        "Lost In Play",
        "Lost Out",
    }
)


@dataclass(frozen=True)
class EventCount:
    count: int
    event_ids: tuple[str, ...]


@dataclass(frozen=True)
class DefensiveStats:
    pressures: EventCount
    high_pressures: EventCount
    counterpressures: EventCount
    pressures_without_location: EventCount

    tackles: EventCount
    favourable_tackles: EventCount
    unfavourable_tackles: EventCount
    unknown_tackle_outcomes: EventCount

    favourable_tackle_pct: float | None

    interceptions: EventCount
    ball_recoveries: EventCount
    failed_recoveries: EventCount
    clearances: EventCount
    block_events: EventCount


def build_event_count(
    event_ids: list[str],
) -> EventCount:
    return EventCount(
        count=len(event_ids),
        event_ids=tuple(event_ids),
    )


def get_event_payload(
    event: Event,
    payload_name: str,
) -> dict:
    payload = event.raw_data.get(
        payload_name,
        {},
    )

    if not isinstance(payload, dict):
        raise ValueError(
            f"Invalid {payload_name} payload "
            f"for event {event.event_id}"
        )

    return payload


def get_named_value(
    payload: dict,
    field_name: str,
) -> str | None:
    value = payload.get(field_name)

    if not isinstance(value, dict):
        return None

    name = value.get("name")

    if not isinstance(name, str):
        return None

    return name


def calculate_defensive_stats(
    events: list[Event],
) -> DefensiveStats:
    evidence: dict[str, list[str]] = defaultdict(list)

    for event in events:
        if event.period not in MATCH_PLAY_PERIODS:
            continue

        event_id = event.event_id
        event_type = event.event_type

        if event_type == "Pressure":
            evidence["pressures"].append(event_id)

            location = get_location(
                event.raw_data.get("location")
            )

            if location is None:
                evidence["pressures_without_location"].append(
                    event_id
                )

            elif is_in_final_third(location):
                evidence["high_pressures"].append(
                    event_id
                )

            if event.raw_data.get("counterpress") is True:
                evidence["counterpressures"].append(
                    event_id
                )

        elif event_type == "Duel":
            duel = get_event_payload(
                event,
                "duel",
            )

            duel_type = get_named_value(
                duel,
                "type",
            )

            if duel_type != "Tackle":
                continue

            evidence["tackles"].append(event_id)

            outcome = get_named_value(
                duel,
                "outcome",
            )

            if outcome in FAVOURABLE_TACKLE_OUTCOMES:
                evidence["favourable_tackles"].append(
                    event_id
                )

            elif outcome in UNFAVOURABLE_TACKLE_OUTCOMES:
                evidence["unfavourable_tackles"].append(
                    event_id
                )

            else:
                evidence["unknown_tackle_outcomes"].append(
                    event_id
                )

        elif event_type == "Interception":
            evidence["interceptions"].append(
                event_id
            )

        elif event_type == "Ball Recovery":
            recovery = get_event_payload(
                event,
                "ball_recovery",
            )

            if recovery.get("recovery_failure") is True:
                evidence["failed_recoveries"].append(
                    event_id
                )

            else:
                evidence["ball_recoveries"].append(
                    event_id
                )

        elif event_type == "Clearance":
            evidence["clearances"].append(
                event_id
            )

        elif event_type == "Block":
            evidence["block_events"].append(
                event_id
            )

    tackles = build_event_count(
        evidence["tackles"]
    )

    favourable_tackles = build_event_count(
        evidence["favourable_tackles"]
    )

    unfavourable_tackles = build_event_count(
        evidence["unfavourable_tackles"]
    )

    unknown_tackle_outcomes = build_event_count(
        evidence["unknown_tackle_outcomes"]
    )

    favourable_tackle_pct = None

    if unknown_tackle_outcomes.count == 0:
        favourable_tackle_pct = calculate_percentage(
            favourable_tackles.count,
            tackles.count,
        )

    return DefensiveStats(
        pressures=build_event_count(
            evidence["pressures"]
        ),
        high_pressures=build_event_count(
            evidence["high_pressures"]
        ),
        counterpressures=build_event_count(
            evidence["counterpressures"]
        ),
        pressures_without_location=build_event_count(
            evidence["pressures_without_location"]
        ),
        tackles=tackles,
        favourable_tackles=favourable_tackles,
        unfavourable_tackles=unfavourable_tackles,
        unknown_tackle_outcomes=unknown_tackle_outcomes,
        favourable_tackle_pct=favourable_tackle_pct,
        interceptions=build_event_count(
            evidence["interceptions"]
        ),
        ball_recoveries=build_event_count(
            evidence["ball_recoveries"]
        ),
        failed_recoveries=build_event_count(
            evidence["failed_recoveries"]
        ),
        clearances=build_event_count(
            evidence["clearances"]
        ),
        block_events=build_event_count(
            evidence["block_events"]
        ),
    )


def get_team_defensive_stats(
    session: Session,
    match_id: int,
    team_id: int,
) -> DefensiveStats:
    validate_team_match(
        session,
        match_id,
        team_id,
    )

    events = get_match_events(
        session,
        match_id,
        team_id=team_id,
        periods=MATCH_PLAY_PERIODS,
    )

    return calculate_defensive_stats(events)