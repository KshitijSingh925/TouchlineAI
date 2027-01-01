from datetime import date

import pytest

from app.analytics.defending import (
    calculate_defensive_stats,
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
    team_id: int = 10,
    player_id: int = 101,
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
    **kwargs,
) -> Event:
    return make_event(
        event_id,
        "Shot",
        {
            "shot": {
                "outcome": {
                    "name": "Goal",
                },
                "statsbomb_xg": 0.40,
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


# TEST 1
def test_calculate_player_match_stats():
    events = [
        make_shot("shot-1"),
        make_pass("pass-1"),
        make_pressure("pressure-1"),
    ]

    result = calculate_player_match_stats(
        events,
        match_id=7001,
        team_id=10,
        player_id=101,
    )

    assert result.match_id == 7001
    assert result.team_id == 10
    assert result.player_id == 101

    assert result.observed_event_count == 3

    assert result.shooting.total_shots == 1
    assert result.shooting.goals_from_shots == 1

    assert result.shooting.expected_goals == pytest.approx(0.40)

    assert result.progression.passes.progressive_actions == 1

    assert result.progression.passes.final_third_entries == 1

    assert result.defending.pressures.count == 1
    assert result.defending.high_pressures.count == 1
    assert result.defending.counterpressures.count == 1


# TEST 2
def test_matches_individual_analytics_engines():
    events = [
        make_shot("shot-1"),
        make_pass("pass-1"),
        make_pressure("pressure-1"),
    ]

    result = calculate_player_match_stats(
        events,
        match_id=7001,
        team_id=10,
        player_id=101,
    )

    assert result.shooting == calculate_shooting_stats(events)

    assert result.passing == calculate_passing_stats(events)

    assert result.progression == calculate_progression_stats(events)

    assert result.defending == calculate_defensive_stats(events)


# TEST 3 - 5
@pytest.mark.parametrize(
    "match_id, team_id, player_id",
    [
        (7002, 10, 101),
        (7001, 20, 101),
        (7001, 10, 102),
    ],
)
def test_rejects_mismatched_player_scope(
    match_id,
    team_id,
    player_id,
):
    events = [
        make_pressure(
            "pressure-1",
        ),
        make_pressure(
            "invalid-pressure",
            match_id=match_id,
            team_id=team_id,
            player_id=player_id,
        ),
    ]

    with pytest.raises(
        ValueError,
        match=("Event invalid-pressure does not belong to the requested player scope"),
    ):
        calculate_player_match_stats(
            events,
            match_id=7001,
            team_id=10,
            player_id=101,
        )


# TEST 6
def test_excludes_penalty_shootout_events():
    events = [
        make_shot(
            "shot-1",
            period=1,
        ),
        make_shot(
            "shot-2",
            period=4,
        ),
        make_shot(
            "shot-3",
            period=5,
        ),
    ]

    result = calculate_player_match_stats(
        events,
        match_id=7001,
        team_id=10,
        player_id=101,
    )

    assert result.observed_event_count == 2
    assert result.shooting.total_shots == 2
    assert result.shooting.goals_from_shots == 2

    assert result.shooting.expected_goals == pytest.approx(0.80)

    assert result.observed_event_ids == (
        "shot-1",
        "shot-2",
    )


# TEST 7
def test_handles_zero_activity_in_metric():
    events = [
        make_pressure("pressure-1"),
    ]

    result = calculate_player_match_stats(
        events,
        match_id=7001,
        team_id=10,
        player_id=101,
    )

    assert result.observed_event_count == 1

    assert result.shooting.total_shots == 0
    assert result.shooting.goals_from_shots == 0

    assert result.shooting.conversion_rate_pct is None

    assert result.defending.pressures.count == 1
    assert result.defending.tackles.count == 0

    assert result.defending.favourable_tackle_pct is None


# TEST 8-9
@pytest.mark.parametrize(
    "periods",
    [
        [],
        [5],
    ],
)
def test_rejects_no_match_play_events(
    periods,
):
    events = [
        make_shot(
            f"shot-{index}",
            period=period,
        )
        for index, period in enumerate(periods)
    ]

    with pytest.raises(
        ValueError,
        match=("No match-play events found for player 101"),
    ):
        calculate_player_match_stats(
            events,
            match_id=7001,
            team_id=10,
            player_id=101,
        )


# TEST 10
def test_preserves_player_evidence():
    events = [
        make_shot("shot-1"),
        make_pass("pass-1"),
        make_pressure("pressure-1"),
    ]

    result = calculate_player_match_stats(
        events,
        match_id=7001,
        team_id=10,
        player_id=101,
    )

    assert result.observed_event_ids == (
        "shot-1",
        "pass-1",
        "pressure-1",
    )

    assert result.observed_event_count == len(result.observed_event_ids)

    assert result.shooting.shot_event_ids == ("shot-1",)

    assert result.progression.passes.progressive_event_ids == ("pass-1",)

    assert result.defending.pressures.event_ids == ("pressure-1",)

    all_event_ids = set(result.observed_event_ids)

    assert set(result.shooting.shot_event_ids).issubset(all_event_ids)

    assert set(result.defending.pressures.event_ids).issubset(all_event_ids)


# REUSABLE PLAYER DB FIXTURE
@pytest.fixture
def player_session(session_factory):
    with session_factory() as session:
        competition = CompetitionSeason(
            competition_id=1,
            season_id=1,
            competition_name="Test Competition",
            season_name="Test Season",
            country_name="Test Country",
            competition_gender="male",
        )

        home_team = Team(
            team_id=10,
            team_name="Home Team",
        )

        away_team = Team(
            team_id=20,
            team_name="Away Team",
        )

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
            Player(
                player_id=103,
                player_name="Player Without Events",
            ),
        ]

        session.add_all(
            [
                competition,
                home_team,
                away_team,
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
                "player-101-shot",
                player_id=101,
                event_index=1,
            ),
            make_pass(
                "player-101-pass",
                player_id=101,
                event_index=2,
            ),
            make_pressure(
                "player-101-pressure",
                player_id=101,
                event_index=3,
            ),
            make_shot(
                "player-102-shot",
                player_id=102,
                event_index=4,
            ),
            make_pressure(
                "player-201-pressure",
                team_id=20,
                player_id=201,
                event_index=5,
            ),
            make_shot(
                "player-101-shootout",
                player_id=101,
                event_index=6,
                period=5,
            ),
            make_shot(
                "player-101-other-match",
                match_id=7002,
                player_id=101,
                event_index=1,
            ),
        ]

        session.add_all(events)
        session.commit()

        yield session


# TEST 11
def test_get_player_match_stats(
    player_session,
):
    result = get_player_match_stats(
        player_session,
        match_id=7001,
        team_id=10,
        player_id=101,
    )

    assert result.match_id == 7001
    assert result.team_id == 10
    assert result.player_id == 101

    assert result.observed_event_count == 3

    assert result.observed_event_ids == (
        "player-101-shot",
        "player-101-pass",
        "player-101-pressure",
    )

    assert result.shooting.total_shots == 1
    assert result.shooting.goals_from_shots == 1

    assert result.shooting.expected_goals == pytest.approx(0.40)

    assert result.defending.pressures.count == 1

    assert result.progression.passes.progressive_actions == 1


# TEST 12
def test_returns_separate_player_profiles(
    player_session,
):
    home_player = get_player_match_stats(
        player_session,
        match_id=7001,
        team_id=10,
        player_id=102,
    )

    away_player = get_player_match_stats(
        player_session,
        match_id=7001,
        team_id=20,
        player_id=201,
    )

    assert home_player.observed_event_count == 1
    assert home_player.shooting.total_shots == 1
    assert home_player.defending.pressures.count == 0

    assert away_player.observed_event_count == 1
    assert away_player.shooting.total_shots == 0
    assert away_player.defending.pressures.count == 1

    assert set(home_player.observed_event_ids).isdisjoint(
        away_player.observed_event_ids
    )


# TEST 13 - 15
@pytest.mark.parametrize(
    "match_id, team_id, player_id, error_message",
    [
        (
            9999,
            10,
            101,
            "Match 9999 not found",
        ),
        (
            7001,
            999,
            101,
            "Team 999 did not participate",
        ),
        (
            7001,
            10,
            999,
            "Player 999 not found",
        ),
    ],
)
def test_rejects_invalid_player_scope(
    player_session,
    match_id,
    team_id,
    player_id,
    error_message,
):
    with pytest.raises(
        ValueError,
        match=error_message,
    ):
        get_player_match_stats(
            player_session,
            match_id=match_id,
            team_id=team_id,
            player_id=player_id,
        )


# TEST 16 - 17
@pytest.mark.parametrize(
    "team_id, player_id",
    [
        (10, 103),
        (10, 201),
    ],
)
def test_rejects_players_without_scoped_events(
    player_session,
    team_id,
    player_id,
):
    with pytest.raises(
        ValueError,
        match=(f"No match-play events found for player {player_id}"),
    ):
        get_player_match_stats(
            player_session,
            match_id=7001,
            team_id=team_id,
            player_id=player_id,
        )
