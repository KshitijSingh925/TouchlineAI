from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.analytics.common import (
    MATCH_PLAY_PERIODS,
    validate_team_match,
)
from app.analytics.defending import (
    DefensiveStats,
    calculate_defensive_stats,
)
from app.analytics.passing import (
    PassingStats,
    calculate_passing_stats,
)
from app.analytics.progression import (
    ProgressionStats,
    calculate_progression_stats,
)
from app.analytics.shooting import (
    ShootingStats,
    calculate_shooting_stats,
)
from app.database.models import Event
from app.database.repositories.entities import get_player
from app.database.repositories.events import get_match_events


@dataclass(frozen=True)
class PlayerMatchStats:
    match_id: int
    team_id: int
    player_id: int

    observed_event_ids: tuple[str, ...]

    shooting: ShootingStats
    passing: PassingStats
    progression: ProgressionStats
    defending: DefensiveStats

    @property
    def observed_event_count(self) -> int:
        return len(self.observed_event_ids)


def calculate_player_match_stats(
    events: list[Event],
    *,
    match_id: int,
    team_id: int,
    player_id: int,
) -> PlayerMatchStats:
    eligible_events = [event for event in events if event.period in MATCH_PLAY_PERIODS]

    for event in eligible_events:
        if (
            event.match_id != match_id
            or event.team_id != team_id
            or event.player_id != player_id
        ):
            raise ValueError(
                f"Event {event.event_id} does not belong to the requested player scope"
            )

    if not eligible_events:
        raise ValueError(
            f"No match-play events found for player "
            f"{player_id} in match {match_id} "
            f"for team {team_id}"
        )

    return PlayerMatchStats(
        match_id=match_id,
        team_id=team_id,
        player_id=player_id,
        observed_event_ids=tuple(event.event_id for event in eligible_events),
        shooting=calculate_shooting_stats(eligible_events),
        passing=calculate_passing_stats(eligible_events),
        progression=calculate_progression_stats(eligible_events),
        defending=calculate_defensive_stats(eligible_events),
    )


def get_player_match_stats(
    session: Session,
    match_id: int,
    team_id: int,
    player_id: int,
) -> PlayerMatchStats:
    validate_team_match(
        session,
        match_id,
        team_id,
    )

    player = get_player(
        session,
        player_id,
    )

    if player is None:
        raise ValueError(f"Player {player_id} not found")

    events = get_match_events(
        session,
        match_id,
        team_id=team_id,
        player_id=player_id,
        periods=MATCH_PLAY_PERIODS,
    )

    return calculate_player_match_stats(
        events,
        match_id=match_id,
        team_id=team_id,
        player_id=player_id,
    )
