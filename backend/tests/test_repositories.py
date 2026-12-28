from datetime import date

import pytest

from app.database.models import (
    CompetitionSeason,
    Event,
    Match,
    Player,
    Team,
)

from app.database.repositories.entities import (
    get_event_players,
    get_player,
    get_team,
)

from app.database.repositories.events import (
    get_match_events,
)

from app.database.repositories.matches import (
    get_match,
    list_competition_seasons,
    list_matches,
)


@pytest.fixture
def seeded_session(session_factory):
    with session_factory() as session:
        with session.begin():
            session.add(
                CompetitionSeason(
                    competition_id=100,
                    season_id=200,
                    competition_name="Test Cup",
                    season_name="2026",
                    country_name="Test Country",
                    competition_gender="male",
                )
            )

            session.add_all(
                [
                    Team(
                        team_id=10,
                        team_name="Team A",
                    ),
                    Team(
                        team_id=20,
                        team_name="Team B",
                    ),
                    Player(
                        player_id=101,
                        player_name="Player A",
                    ),
                    Player(
                        player_id=201,
                        player_name="Player B",
                    ),
                ]
            )

            session.flush()

            session.add_all(
                [
                    Match(
                        match_id=7001,
                        competition_id=100,
                        season_id=200,
                        home_team_id=10,
                        away_team_id=20,
                        match_date=date(2026, 1, 1),
                        home_score=1,
                        away_score=0,
                        raw_data={},
                    ),
                    Match(
                        match_id=7002,
                        competition_id=100,
                        season_id=200,
                        home_team_id=20,
                        away_team_id=10,
                        match_date=date(2026, 1, 2),
                        home_score=0,
                        away_score=0,
                        raw_data={},
                    ),
                ]
            )

            session.flush()

            session.add_all(
                [
                    Event(
                        event_id="event-002",
                        match_id=7001,
                        team_id=10,
                        player_id=101,
                        event_index=2,
                        event_type="Shot",
                        period=1,
                        minute=15,
                        second=0,
                        raw_data={},
                    ),
                    Event(
                        event_id="event-001",
                        match_id=7001,
                        team_id=10,
                        player_id=101,
                        event_index=1,
                        event_type="Pass",
                        period=1,
                        minute=14,
                        second=50,
                        raw_data={},
                    ),
                    Event(
                        event_id="event-003",
                        match_id=7001,
                        team_id=20,
                        player_id=201,
                        event_index=3,
                        event_type="Pressure",
                        period=2,
                        minute=50,
                        second=0,
                        raw_data={},
                    ),
                    Event(
                        event_id="event-004",
                        match_id=7002,
                        team_id=10,
                        player_id=101,
                        event_index=1,
                        event_type="Shot",
                        period=1,
                        minute=10,
                        second=0,
                        raw_data={},
                    ),
                ]
            )

        yield session


# TEST 1
def test_get_match(seeded_session):
    match = get_match(
        seeded_session,
        7001,
    )

    assert match is not None
    assert match.match_id == 7001
    assert match.home_score == 1
    assert match.away_score == 0


# TEST 2
def test_get_match_returns_none_for_unknown_id(
    seeded_session,
):
    match = get_match(
        seeded_session,
        9999,
    )

    assert match is None


# TEST 3
def test_list_competition_seasons(
    seeded_session,
):
    competitions = list_competition_seasons(seeded_session)

    assert len(competitions) == 1
    assert competitions[0].competition_id == 100
    assert competitions[0].season_id == 200


# TEST 4
def test_list_matches(seeded_session):
    matches = list_matches(
        seeded_session,
        competition_id=100,
        season_id=200,
    )

    assert [match.match_id for match in matches] == [7001, 7002]


# TEST 5
def test_get_team_and_player(
    seeded_session,
):
    team = get_team(
        seeded_session,
        10,
    )

    player = get_player(
        seeded_session,
        101,
    )

    assert team.team_name == "Team A"
    assert player.player_name == "Player A"


# TEST 6
def test_get_match_events_is_ordered_and_isolated(
    seeded_session,
):
    events = get_match_events(
        seeded_session,
        match_id=7001,
    )

    assert len(events) == 3

    assert [event.event_index for event in events] == [1, 2, 3]

    assert all(event.match_id == 7001 for event in events)


# TEST 7
def test_filter_events_by_team(
    seeded_session,
):
    events = get_match_events(
        seeded_session,
        match_id=7001,
        team_id=10,
    )

    assert len(events) == 2

    assert all(event.team_id == 10 for event in events)


# TEST 8
def test_filter_events_by_player_and_type(
    seeded_session,
):
    events = get_match_events(
        seeded_session,
        match_id=7001,
        player_id=101,
        event_type="Shot",
    )

    assert len(events) == 1
    assert events[0].event_type == "Shot"
    assert events[0].player_id == 101


# TEST 9
def test_filter_events_by_period(
    seeded_session,
):
    events = get_match_events(
        seeded_session,
        match_id=7001,
        periods=[2],
    )

    assert len(events) == 1
    assert events[0].period == 2
    assert events[0].event_type == "Pressure"


# TEST 10
def test_get_event_players_returns_unique_players(
    seeded_session,
):
    players = get_event_players(
        seeded_session,
        match_id=7001,
    )

    assert len(players) == 2

    assert {player.player_id for player in players} == {101, 201}


# TEST 11
def test_combined_filters_return_no_results(
    seeded_session,
):
    events = get_match_events(
        seeded_session,
        match_id=7001,
        team_id=20,
        event_type="Shot",
    )

    assert events == []
