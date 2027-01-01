from collections import defaultdict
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
from app.analytics.player import (
    PlayerMatchStats,
    calculate_player_match_stats,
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
from app.database.repositories.events import get_match_events
from app.database.repositories.matches import get_match


@dataclass(frozen=True)
class TeamMatchStats:
    match_id: int
    team_id: int

    observed_event_ids: tuple[str, ...]

    shooting: ShootingStats
    passing: PassingStats
    progression: ProgressionStats
    defending: DefensiveStats

    players: tuple[PlayerMatchStats, ...]

    @property
    def observed_event_count(self) -> int:
        return len(self.observed_event_ids)

    @property
    def observed_player_count(self) -> int:
        return len(self.players)


@dataclass(frozen=True)
class MatchStats:
    match_id: int

    home_score: int | None
    away_score: int | None

    home: TeamMatchStats
    away: TeamMatchStats

    unassigned_event_ids: tuple[str, ...]

    @property
    def unassigned_event_count(self) -> int:
        return len(self.unassigned_event_ids)

    @property
    def observed_event_count(self) -> int:
        return (
            self.home.observed_event_count
            + self.away.observed_event_count
            + self.unassigned_event_count
        )


def calculate_team_match_stats(
    events: list[Event],
    *,
    match_id: int,
    team_id: int,
) -> TeamMatchStats:
    eligible_events = [event for event in events if event.period in MATCH_PLAY_PERIODS]

    if not eligible_events:
        raise ValueError(
            f"No match-play events found for team {team_id} in match {match_id}"
        )

    player_events: dict[int, list[Event]] = defaultdict(list)

    for event in eligible_events:
        if event.match_id != match_id or event.team_id != team_id:
            raise ValueError(
                f"Event {event.event_id} does not belong to the requested team scope"
            )

        if event.player_id is not None:
            player_events[event.player_id].append(event)

    players = tuple(
        calculate_player_match_stats(
            player_events[player_id],
            match_id=match_id,
            team_id=team_id,
            player_id=player_id,
        )
        for player_id in sorted(player_events)
    )

    return TeamMatchStats(
        match_id=match_id,
        team_id=team_id,
        observed_event_ids=tuple(event.event_id for event in eligible_events),
        shooting=calculate_shooting_stats(eligible_events),
        passing=calculate_passing_stats(eligible_events),
        progression=calculate_progression_stats(eligible_events),
        defending=calculate_defensive_stats(eligible_events),
        players=players,
    )


def calculate_match_stats(
    events: list[Event],
    *,
    match_id: int,
    home_team_id: int,
    away_team_id: int,
    home_score: int | None,
    away_score: int | None,
) -> MatchStats:
    if home_team_id == away_team_id:
        raise ValueError("Home and away teams must be different")

    home_events: list[Event] = []
    away_events: list[Event] = []
    unassigned_event_ids: list[str] = []

    for event in events:
        if event.period not in MATCH_PLAY_PERIODS:
            continue

        if event.match_id != match_id:
            raise ValueError(
                f"Event {event.event_id} does not belong to match {match_id}"
            )

        if event.team_id == home_team_id:
            home_events.append(event)

        elif event.team_id == away_team_id:
            away_events.append(event)

        elif event.team_id is None:
            unassigned_event_ids.append(event.event_id)

        else:
            raise ValueError(
                f"Event {event.event_id} belongs to unexpected team {event.team_id}"
            )

    home_stats = calculate_team_match_stats(
        home_events,
        match_id=match_id,
        team_id=home_team_id,
    )

    away_stats = calculate_team_match_stats(
        away_events,
        match_id=match_id,
        team_id=away_team_id,
    )

    return MatchStats(
        match_id=match_id,
        home_score=home_score,
        away_score=away_score,
        home=home_stats,
        away=away_stats,
        unassigned_event_ids=tuple(unassigned_event_ids),
    )


def get_team_match_stats(
    session: Session,
    match_id: int,
    team_id: int,
) -> TeamMatchStats:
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

    return calculate_team_match_stats(
        events,
        match_id=match_id,
        team_id=team_id,
    )


def get_match_stats(
    session: Session,
    match_id: int,
) -> MatchStats:
    match = get_match(
        session,
        match_id,
    )

    if match is None:
        raise ValueError(f"Match {match_id} not found")

    events = get_match_events(
        session,
        match_id,
        periods=MATCH_PLAY_PERIODS,
    )

    return calculate_match_stats(
        events,
        match_id=match.match_id,
        home_team_id=match.home_team_id,
        away_team_id=match.away_team_id,
        home_score=match.home_score,
        away_score=match.away_score,
    )
