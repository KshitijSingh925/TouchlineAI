from datetime import date

import pytest

from app.analytics.shooting import (
    calculate_shooting_stats,
    get_team_shooting_stats,
)

from app.database.models import (
    CompetitionSeason,
    Event,
    Match,
    Player,
    Team,
)


@pytest.fixture
def shooting_session(session_factory):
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

            session.add(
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
                )
            )

            session.flush()

            home_shot = make_shot(
                "home-shot",
                "Goal",
                0.40,
            )

            away_shot = make_shot(
                "away-shot",
                "Saved",
                0.20,
            )

            away_shot.team_id = 20
            away_shot.player_id = 201
            away_shot.event_index = 2

            shootout_attempt = make_shot(
                "shootout-shot",
                "Goal",
                0.75,
                period=5,
            )

            shootout_attempt.event_index = 3

            session.add_all(
                [
                    home_shot,
                    away_shot,
                    shootout_attempt,
                ]
            )

        yield session


# Reuasable Shot event builder
def make_shot(
    event_id: str,
    outcome: str,
    xg: float | None,
    period: int = 1,
) -> Event:

    shot_data = {
        "outcome": {
            "name": outcome,
        }
    }

    if xg is not None:
        shot_data["statsbomb_xg"] = xg

    return Event(
        event_id=event_id,
        match_id=7001,
        team_id=10,
        player_id=101,
        event_index=1,
        event_type="Shot",
        period=period,
        minute=10,
        second=0,
        raw_data={
            "shot": shot_data,
        },
    )


# TEST 1


def test_calculate_shooting_stats():
    events = [
        make_shot("shot-1", "Goal", 0.40),
        make_shot("shot-2", "Saved", 0.20),
        make_shot("shot-3", "Blocked", 0.10),
        make_shot("shot-4", "Off T", 0.05),
    ]

    result = calculate_shooting_stats(events)

    assert result.total_shots == 4
    assert result.goals_from_shots == 1
    assert result.shots_on_target == 2

    assert result.expected_goals == pytest.approx(0.75)

    assert result.shooting_accuracy_pct == pytest.approx(50.0)

    assert result.conversion_rate_pct == pytest.approx(25.0)

    assert result.xg_per_shot == pytest.approx(0.1875)

    assert result.goals_minus_xg == pytest.approx(0.25)

    assert result.shots_with_xg == 4
    assert result.shots_without_xg == 0


# TEST 2
def test_excludes_penalty_shootouts():
    events = [
        make_shot("shot-1", "Goal", 0.40, period=1),
        make_shot("shot-2", "Saved", 0.20, period=4),
        make_shot("shot-3", "Goal", 0.75, period=5),
    ]

    result = calculate_shooting_stats(events)

    assert result.total_shots == 2
    assert result.goals_from_shots == 1

    assert result.expected_goals == pytest.approx(0.60)


# TEST 3
def test_handles_zero_shots():
    result = calculate_shooting_stats([])

    assert result.total_shots == 0
    assert result.goals_from_shots == 0
    assert result.shots_on_target == 0
    assert result.expected_goals == 0

    assert result.shooting_accuracy_pct is None
    assert result.conversion_rate_pct is None
    assert result.xg_per_shot is None


# TEST 4
def test_handles_missing_xg():
    events = [
        make_shot("shot-1", "Goal", 0.40),
        make_shot("shot-2", "Saved", None),
    ]

    result = calculate_shooting_stats(events)

    assert result.total_shots == 2

    assert result.shots_with_xg == 1
    assert result.shots_without_xg == 1

    assert result.expected_goals is None
    assert result.xg_per_shot is None
    assert result.goals_minus_xg is None


# TEST 5
@pytest.mark.parametrize(
    "invalid_xg",
    [-0.1, 1.5, float("nan"), float("inf"), True],
)
def test_rejects_invalid_xg(invalid_xg):
    events = [
        make_shot(
            "shot-1",
            "Goal",
            invalid_xg,
        )
    ]

    with pytest.raises(
        ValueError,
        match="Invalid xG",
    ):
        calculate_shooting_stats(events)


# TEST 6
@pytest.mark.parametrize(
    "outcome, expected_on_target",
    [
        ("Goal", 1),
        ("Saved", 1),
        ("Saved To Post", 1),
        ("Blocked", 0),
        ("Off T", 0),
        ("Post", 0),
        ("Wayward", 0),
        ("Saved Off T", 0),
    ],
)
def test_shot_outcome_classification(
    outcome,
    expected_on_target,
):
    events = [make_shot("shot-1", outcome, 0.10)]

    result = calculate_shooting_stats(events)

    assert result.total_shots == 1

    assert result.shots_on_target == expected_on_target


# TEST 7
def test_preserves_shot_event_ids():
    events = [
        make_shot("shot-1", "Goal", 0.40),
        make_shot("shot-2", "Saved", 0.20),
        make_shot("shot-3", "Goal", 0.75, period=5),
    ]

    result = calculate_shooting_stats(events)

    assert result.shot_event_ids == (
        "shot-1",
        "shot-2",
    )


# TEST 8
def test_rejects_unknown_shot_outcome():
    events = [
        make_shot(
            "shot-1",
            "Unknown Outcome",
            0.25,
        )
    ]

    with pytest.raises(
        ValueError,
        match="Invalid shot outcome",
    ):
        calculate_shooting_stats(events)


# TEST 9
def test_ignores_non_shot_events():
    shot = make_shot(
        "shot-1",
        "Goal",
        0.40,
    )

    pass_event = Event(
        event_id="pass-1",
        match_id=7001,
        team_id=10,
        player_id=101,
        event_index=2,
        event_type="Pass",
        period=1,
        minute=10,
        second=5,
        raw_data={},
    )

    result = calculate_shooting_stats([shot, pass_event])

    assert result.total_shots == 1
    assert result.goals_from_shots == 1

    assert result.shot_event_ids == ("shot-1",)


# TEST 10
def test_zero_xg_is_valid():
    events = [
        make_shot(
            "shot-1",
            "Blocked",
            0.0,
        )
    ]

    result = calculate_shooting_stats(events)

    assert result.total_shots == 1

    assert result.expected_goals == pytest.approx(0.0)

    assert result.shots_with_xg == 1
    assert result.shots_without_xg == 0


# TEST 11
def test_get_team_shooting_stats(
    shooting_session,
):
    result = get_team_shooting_stats(
        shooting_session,
        match_id=7001,
        team_id=10,
    )

    assert result.total_shots == 1
    assert result.goals_from_shots == 1
    assert result.shots_on_target == 1

    assert result.expected_goals == pytest.approx(0.40)

    assert result.shot_event_ids == ("home-shot",)


# TEST 12
def test_get_team_shooting_stats_unknown_match(
    shooting_session,
):
    with pytest.raises(
        ValueError,
        match="Match 9999 not found",
    ):
        get_team_shooting_stats(
            shooting_session,
            match_id=9999,
            team_id=10,
        )


# TEST 13
def test_get_team_shooting_stats_invalid_team(
    shooting_session,
):
    with pytest.raises(
        ValueError,
        match="Team 999 did not participate",
    ):
        get_team_shooting_stats(
            shooting_session,
            match_id=7001,
            team_id=999,
        )
