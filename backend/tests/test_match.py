from datetime import date

import pytest

from app.analytics.defending import (
    calculate_defensive_stats,
)
from app.analytics.match import (
    calculate_match_stats,
    calculate_team_match_stats,
    get_match_stats,
    get_team_match_stats,
)
from app.analytics.passing import (
    calculate_passing_stats,
)
from app.analytics.player import (
    calculate_player_match_stats,
    get_player_match_stats,
)
from app.analytics.progression import (
    calculate_progression_stats,
)
from app.analytics.shooting import (
    calculate_shooting_stats,
)
from app.database.models import (
    CompetitionSeason,
    Event,
    Match,
    Player,
    Team,
)


def make_event(
    event_id: str,
    event_type: str,
    raw_data: dict | None = None,
    *,
    match_id: int = 7001,
    team_id: int | None = 10,
    player_id: int | None = 101,
    event_index: int = 1,
    period: int = 1,
) -> Event:
    return Event(
        event_id=event_id,
        match_id=match_id,
        team_id=team_id,
        player_id=player_id,
        event_index=event_index,
        event_type=event_type,
        period=period,
        minute=10,
        second=0,
        raw_data=(raw_data if raw_data is not None else {}),
    )


def make_shot(
    event_id: str,
    *,
    outcome: str = "Goal",
    xg: float = 0.40,
    **kwargs,
) -> Event:
    return make_event(
        event_id,
        "Shot",
        {
            "shot": {
                "outcome": {
                    "name": outcome,
                },
                "statsbomb_xg": xg,
            },
        },
        **kwargs,
    )


def make_pass(
    event_id: str,
    **kwargs,
) -> Event:
    return make_event(
        event_id,
        "Pass",
        {
            "location": [50, 40],
            "pass": {
                "end_location": [80, 40],
                "length": 30.0,
                "angle": 0.0,
                "height": {
                    "name": "Ground Pass",
                },
            },
        },
        **kwargs,
    )


def make_pressure(
    event_id: str,
    **kwargs,
) -> Event:
    return make_event(
        event_id,
        "Pressure",
        {
            "location": [90, 40],
            "counterpress": True,
        },
        **kwargs,
    )


# TEST 1 — Complete team analytics
def test_calculate_team_match_stats():
    events = [
        make_shot("shot-1", player_id=102),
        make_pass("pass-1", player_id=101),
        make_pressure("pressure-1", player_id=101),
        make_event("clearance-1", "Clearance", player_id=None),
        make_shot("shootout-1", period=5),
    ]

    result = calculate_team_match_stats(
        events,
        match_id=7001,
        team_id=10,
    )

    assert result.match_id == 7001
    assert result.team_id == 10

    assert result.observed_event_count == 4
    assert result.observed_player_count == 2

    assert result.shooting.total_shots == 1
    assert result.shooting.expected_goals == pytest.approx(0.40)

    assert result.progression.passes.progressive_actions == 1

    assert result.defending.pressures.count == 1
    assert result.defending.clearances.count == 1

    assert result.observed_event_ids == (
        "shot-1",
        "pass-1",
        "pressure-1",
        "clearance-1",
    )

    assert tuple(player.player_id for player in result.players) == (101, 102)

    player_101 = result.players[0]
    player_102 = result.players[1]

    assert player_101.observed_event_count == 2
    assert player_101.shooting.total_shots == 0
    assert player_101.defending.pressures.count == 1

    assert player_102.observed_event_count == 1
    assert player_102.shooting.total_shots == 1

    assert sum(player.observed_event_count for player in result.players) == 3


# TEST 2 — Consistency with existing analytics engines
def test_team_matches_existing_analytics_engines():
    events = [
        make_shot("shot-1"),
        make_pass("pass-1"),
        make_pressure("pressure-1", player_id=102),
    ]

    result = calculate_team_match_stats(
        events,
        match_id=7001,
        team_id=10,
    )

    assert result.shooting == calculate_shooting_stats(events)
    assert result.passing == calculate_passing_stats(events)
    assert result.progression == calculate_progression_stats(events)
    assert result.defending == calculate_defensive_stats(events)

    expected_player = calculate_player_match_stats(
        events[:2],
        match_id=7001,
        team_id=10,
        player_id=101,
    )

    assert result.players[0] == expected_player


# TESTS 3–4 — Reject mismatched team scope
@pytest.mark.parametrize(
    "match_id, team_id",
    [
        (7002, 10),
        (7001, 20),
    ],
)
def test_rejects_mismatched_team_scope(match_id, team_id):
    events = [
        make_pressure("pressure-1"),
        make_pressure(
            "invalid-pressure",
            match_id=match_id,
            team_id=team_id,
        ),
    ]

    with pytest.raises(
        ValueError,
        match="does not belong to the requested team scope",
    ):
        calculate_team_match_stats(
            events,
            match_id=7001,
            team_id=10,
        )


# TESTS 5–6 — Reject teams without eligible events
@pytest.mark.parametrize(
    "periods",
    [
        [],
        [5],
    ],
)
def test_rejects_team_without_match_play_events(periods):
    events = [
        make_pressure(
            f"pressure-{index}",
            period=period,
        )
        for index, period in enumerate(periods)
    ]

    with pytest.raises(
        ValueError,
        match="No match-play events found for team 10",
    ):
        calculate_team_match_stats(
            events,
            match_id=7001,
            team_id=10,
        )


# TEST 7 — Complete match report
def test_calculate_match_stats():
    events = [
        make_shot(
            "home-shot-1",
            team_id=10,
            player_id=101,
            xg=0.40,
        ),
        make_shot(
            "away-shot-1",
            team_id=20,
            player_id=201,
            outcome="Saved",
            xg=0.20,
        ),
        make_pressure(
            "home-pressure-1",
            team_id=10,
        ),
        make_pressure(
            "away-pressure-1",
            team_id=20,
            player_id=201,
            period=4,
        ),
        make_event(
            "unassigned-1",
            "Half Start",
            team_id=None,
            player_id=None,
        ),
        make_shot(
            "shootout-1",
            team_id=10,
            period=5,
        ),
    ]

    result = calculate_match_stats(
        events,
        match_id=7001,
        home_team_id=10,
        away_team_id=20,
        home_score=2,
        away_score=1,
    )

    assert result.match_id == 7001

    assert result.home_score == 2
    assert result.away_score == 1

    assert result.home.team_id == 10
    assert result.away.team_id == 20

    assert result.home.observed_event_count == 2
    assert result.away.observed_event_count == 2

    assert result.home.shooting.total_shots == 1
    assert result.away.shooting.total_shots == 1

    assert result.home.shooting.expected_goals == pytest.approx(0.40)
    assert result.away.shooting.expected_goals == pytest.approx(0.20)

    assert result.home.shooting.goals_from_shots == 1
    assert result.away.shooting.goals_from_shots == 0

    assert result.home.defending.pressures.count == 1
    assert result.away.defending.pressures.count == 1

    assert result.unassigned_event_ids == ("unassigned-1",)
    assert result.unassigned_event_count == 1
    assert result.observed_event_count == 5

    assert set(result.home.observed_event_ids).isdisjoint(
        result.away.observed_event_ids
    )

    assert result.home.observed_player_count == 1
    assert result.away.observed_player_count == 1


# TESTS 8–9 — Reject invalid match events
@pytest.mark.parametrize(
    "match_id, team_id, error_message",
    [
        (
            7002,
            10,
            "does not belong to match 7001",
        ),
        (
            7001,
            999,
            "belongs to unexpected team 999",
        ),
    ],
)
def test_rejects_invalid_match_events(
    match_id,
    team_id,
    error_message,
):
    events = [
        make_pressure(
            "invalid-event",
            match_id=match_id,
            team_id=team_id,
        ),
    ]

    with pytest.raises(
        ValueError,
        match=error_message,
    ):
        calculate_match_stats(
            events,
            match_id=7001,
            home_team_id=10,
            away_team_id=20,
            home_score=2,
            away_score=1,
        )


# TEST 10 — Reject identical home and away teams
def test_rejects_identical_match_teams():
    with pytest.raises(
        ValueError,
        match="Home and away teams must be different",
    ):
        calculate_match_stats(
            [],
            match_id=7001,
            home_team_id=10,
            away_team_id=10,
            home_score=0,
            away_score=0,
        )


# TESTS 11–12 — Reject incomplete match reports
@pytest.mark.parametrize(
    "existing_team_id, missing_team_id",
    [
        (10, 20),
        (20, 10),
    ],
)
def test_rejects_match_with_missing_team_events(
    existing_team_id,
    missing_team_id,
):
    events = [
        make_pressure(
            "pressure-1",
            team_id=existing_team_id,
            player_id=None,
        ),
    ]

    with pytest.raises(
        ValueError,
        match=(f"No match-play events found for team {missing_team_id}"),
    ):
        calculate_match_stats(
            events,
            match_id=7001,
            home_team_id=10,
            away_team_id=20,
            home_score=2,
            away_score=1,
        )


# TEST 13 — Team events without individual players
def test_handles_team_events_without_players():
    events = [
        make_event(
            "clearance-1",
            "Clearance",
            player_id=None,
        ),
        make_event(
            "block-1",
            "Block",
            player_id=None,
        ),
    ]

    result = calculate_team_match_stats(
        events,
        match_id=7001,
        team_id=10,
    )

    assert result.observed_event_count == 2
    assert result.observed_player_count == 0

    assert result.players == ()

    assert result.defending.clearances.count == 1
    assert result.defending.block_events.count == 1


# REUASABLE DB FIXTURE


@pytest.fixture
def match_session(session_factory):
    with session_factory() as session:
        competition = CompetitionSeason(
            competition_id=1,
            season_id=1,
            competition_name="Test Competition",
            season_name="Test Season",
            country_name="Test Country",
            competition_gender="male",
        )

        teams = [
            Team(
                team_id=10,
                team_name="Home Team",
            ),
            Team(
                team_id=20,
                team_name="Away Team",
            ),
        ]

        players = [
            Player(
                player_id=101,
                player_name="Home Player One",
            ),
            Player(
                player_id=102,
                player_name="Home Player Two",
            ),
            Player(
                player_id=201,
                player_name="Away Player One",
            ),
        ]

        session.add_all(
            [
                competition,
                *teams,
                *players,
            ]
        )

        session.flush()

        matches = [
            Match(
                match_id=7001,
                competition_id=1,
                season_id=1,
                home_team_id=10,
                away_team_id=20,
                match_date=date(2022, 12, 18),
                home_score=2,
                away_score=1,
                raw_data={},
            ),
            Match(
                match_id=7002,
                competition_id=1,
                season_id=1,
                home_team_id=10,
                away_team_id=20,
                match_date=date(2022, 12, 20),
                home_score=1,
                away_score=0,
                raw_data={},
            ),
        ]

        session.add_all(matches)
        session.flush()

        events = [
            make_shot(
                "home-shot-1",
                player_id=101,
                event_index=1,
            ),
            make_pass(
                "home-pass-1",
                player_id=102,
                event_index=2,
            ),
            make_event(
                "home-clearance-1",
                "Clearance",
                player_id=None,
                event_index=3,
            ),
            make_shot(
                "away-shot-1",
                team_id=20,
                player_id=201,
                outcome="Saved",
                xg=0.20,
                event_index=4,
            ),
            make_event(
                "unassigned-1",
                "Half Start",
                team_id=None,
                player_id=None,
                event_index=5,
            ),
            make_pressure(
                "away-pressure-1",
                team_id=20,
                player_id=201,
                event_index=6,
            ),
            make_shot(
                "shootout-1",
                player_id=101,
                period=5,
                event_index=7,
            ),
            make_shot(
                "other-match-shot",
                match_id=7002,
                player_id=101,
                event_index=1,
            ),
        ]

        session.add_all(events)
        session.commit()

        yield session


# TEST 14 — Unified match database service
def test_get_match_stats(match_session):
    result = get_match_stats(
        match_session,
        match_id=7001,
    )

    assert result.match_id == 7001

    assert result.home_score == 2
    assert result.away_score == 1

    assert result.home.team_id == 10
    assert result.away.team_id == 20

    assert result.home.observed_event_count == 3
    assert result.away.observed_event_count == 2

    assert result.unassigned_event_count == 1
    assert result.observed_event_count == 6

    assert result.home.observed_event_ids == (
        "home-shot-1",
        "home-pass-1",
        "home-clearance-1",
    )

    assert result.away.observed_event_ids == (
        "away-shot-1",
        "away-pressure-1",
    )

    assert result.unassigned_event_ids == ("unassigned-1",)

    assert result.home.shooting.total_shots == 1
    assert result.away.shooting.total_shots == 1

    assert result.home.observed_player_count == 2
    assert result.away.observed_player_count == 1

    assert result.home.defending.clearances.count == 1

    assert result.home.progression.passes.progressive_actions == 1

    expected_player = get_player_match_stats(
        match_session,
        match_id=7001,
        team_id=10,
        player_id=101,
    )

    assert result.home.players[0] == expected_player


# TEST 15 — Consistency between team and match services
def test_get_team_match_stats(match_session):
    match_result = get_match_stats(
        match_session,
        match_id=7001,
    )

    home_result = get_team_match_stats(
        match_session,
        match_id=7001,
        team_id=10,
    )

    away_result = get_team_match_stats(
        match_session,
        match_id=7001,
        team_id=20,
    )

    assert home_result == match_result.home
    assert away_result == match_result.away

    assert home_result.observed_event_count == 3
    assert away_result.observed_event_count == 2

    assert set(home_result.observed_event_ids).isdisjoint(
        away_result.observed_event_ids
    )


# TEST 16 — Unknown match validation
def test_get_match_stats_rejects_unknown_match(match_session):
    with pytest.raises(
        ValueError,
        match="Match 9999 not found",
    ):
        get_match_stats(
            match_session,
            match_id=9999,
        )


# TESTS 17–18 — Invalid team service scope
@pytest.mark.parametrize(
    "match_id, team_id, error_message",
    [
        (
            9999,
            10,
            "Match 9999 not found",
        ),
        (
            7001,
            999,
            "Team 999 did not participate",
        ),
    ],
)
def test_get_team_match_stats_rejects_invalid_scope(
    match_session,
    match_id,
    team_id,
    error_message,
):
    with pytest.raises(
        ValueError,
        match=error_message,
    ):
        get_team_match_stats(
            match_session,
            match_id=match_id,
            team_id=team_id,
        )
