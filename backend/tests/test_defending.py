from datetime import date

import pytest

from app.analytics.defending import (
    calculate_defensive_stats,
    get_team_defensive_stats,
)
from app.database.models import (
    CompetitionSeason,
    Event,
    Match,
    Team,
)


def make_event(
    event_id: str,
    event_type: str,
    raw_data: dict | None = None,
    *,
    period: int = 1,
    match_id: int = 7001,
    team_id: int = 10,
    event_index: int = 1,
) -> Event:
    return Event(
        event_id=event_id,
        match_id=match_id,
        team_id=team_id,
        player_id=None,
        event_index=event_index,
        event_type=event_type,
        period=period,
        minute=10,
        second=0,
        raw_data=(raw_data if raw_data is not None else {}),
    )


def make_tackle(
    event_id: str,
    outcome: str | None,
) -> Event:
    duel = {
        "type": {
            "name": "Tackle",
        }
    }

    if outcome is not None:
        duel["outcome"] = {
            "name": outcome,
        }

    return make_event(
        event_id,
        "Duel",
        {
            "duel": duel,
        },
    )


@pytest.fixture
def defensive_session(session_factory):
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

        session.add_all(
            [
                competition,
                home_team,
                away_team,
            ]
        )

        session.flush()

        match_one = Match(
            match_id=7001,
            competition_id=1,
            season_id=1,
            home_team_id=10,
            away_team_id=20,
            match_date=date(2022, 12, 18),
            home_score=2,
            away_score=1,
            raw_data={},
        )

        match_two = Match(
            match_id=7002,
            competition_id=1,
            season_id=1,
            home_team_id=10,
            away_team_id=20,
            match_date=date(2022, 12, 20),
            home_score=1,
            away_score=0,
            raw_data={},
        )

        session.add_all(
            [
                match_one,
                match_two,
            ]
        )

        session.flush()

        events = [
            make_event(
                "home-pressure-1",
                "Pressure",
                {
                    "location": [90, 40],
                },
                match_id=7001,
                team_id=10,
                event_index=1,
            ),
            make_event(
                "home-pressure-2",
                "Pressure",
                {
                    "location": [50, 40],
                },
                match_id=7001,
                team_id=10,
                event_index=2,
            ),
            make_event(
                "away-pressure-1",
                "Pressure",
                {
                    "location": [100, 40],
                },
                match_id=7001,
                team_id=20,
                event_index=3,
            ),
            make_event(
                "other-match-pressure",
                "Pressure",
                {
                    "location": [95, 40],
                },
                match_id=7002,
                team_id=10,
                event_index=1,
            ),
            make_event(
                "shootout-pressure",
                "Pressure",
                period=5,
                match_id=7001,
                team_id=10,
                event_index=4,
            ),
        ]

        session.add_all(events)
        session.commit()

        yield session


# TEST 1
def test_calculate_defensive_stats():
    events = [
        make_event(
            "pressure-1",
            "Pressure",
            {
                "location": [85, 40],
                "counterpress": True,
            },
        ),
        make_event(
            "pressure-2",
            "Pressure",
            {
                "location": [50, 40],
            },
        ),
        make_tackle("tackle-1", "Won"),
        make_tackle("tackle-2", "Lost In Play"),
        make_event(
            "interception-1",
            "Interception",
        ),
        make_event(
            "recovery-1",
            "Ball Recovery",
        ),
        make_event(
            "recovery-2",
            "Ball Recovery",
            {
                "ball_recovery": {
                    "recovery_failure": True,
                },
            },
        ),
        make_event(
            "clearance-1",
            "Clearance",
        ),
        make_event(
            "block-1",
            "Block",
        ),
    ]

    result = calculate_defensive_stats(events)

    assert result.pressures.count == 2
    assert result.high_pressures.count == 1
    assert result.counterpressures.count == 1
    assert result.pressures_without_location.count == 0

    assert result.tackles.count == 2
    assert result.favourable_tackles.count == 1
    assert result.unfavourable_tackles.count == 1
    assert result.unknown_tackle_outcomes.count == 0

    assert result.favourable_tackle_pct == pytest.approx(50.0)

    assert result.interceptions.count == 1
    assert result.ball_recoveries.count == 1
    assert result.failed_recoveries.count == 1
    assert result.clearances.count == 1
    assert result.block_events.count == 1


# TEST 2
@pytest.mark.parametrize(
    "x, expected_high_pressures",
    [
        (0.0, 0),
        (79.9, 0),
        (80.0, 1),
        (95.0, 1),
        (120.0, 1),
    ],
)
def test_high_pressure_boundary(
    x,
    expected_high_pressures,
):
    events = [
        make_event(
            "pressure-1",
            "Pressure",
            {
                "location": [x, 40],
            },
        )
    ]

    result = calculate_defensive_stats(events)

    assert result.pressures.count == 1

    assert result.high_pressures.count == expected_high_pressures


# TEST 3
def test_counterpress_classification():
    events = [
        make_event(
            "pressure-1",
            "Pressure",
            {
                "location": [50, 40],
                "counterpress": True,
            },
        ),
        make_event(
            "pressure-2",
            "Pressure",
            {
                "location": [90, 40],
                "counterpress": False,
            },
        ),
        make_event(
            "pass-1",
            "Pass",
            {
                "under_pressure": True,
            },
        ),
        make_event(
            "interception-1",
            "Interception",
            {
                "counterpress": True,
            },
        ),
    ]

    result = calculate_defensive_stats(events)

    assert result.pressures.count == 2
    assert result.counterpressures.count == 1
    assert result.high_pressures.count == 1

    assert result.counterpressures.event_ids == ("pressure-1",)


# TEST 4
def test_handles_missing_pressure_location():
    events = [
        make_event(
            "pressure-1",
            "Pressure",
        ),
        make_event(
            "pressure-2",
            "Pressure",
            {
                "location": [90, 40],
            },
        ),
    ]

    result = calculate_defensive_stats(events)

    assert result.pressures.count == 2
    assert result.high_pressures.count == 1

    assert result.pressures_without_location.count == 1

    assert result.pressures_without_location.event_ids == ("pressure-1",)


# TEST 5
@pytest.mark.parametrize(
    "outcome, favourable, unfavourable, unknown",
    [
        ("Won", 1, 0, 0),
        ("Success", 1, 0, 0),
        ("Success In Play", 1, 0, 0),
        ("Success Out", 1, 0, 0),
        ("Lost In Play", 0, 1, 0),
        ("Lost Out", 0, 1, 0),
        ("Unknown Outcome", 0, 0, 1),
        (None, 0, 0, 1),
    ],
)
def test_tackle_outcome_classification(
    outcome,
    favourable,
    unfavourable,
    unknown,
):
    events = [
        make_tackle(
            "tackle-1",
            outcome,
        )
    ]

    result = calculate_defensive_stats(events)

    assert result.tackles.count == 1

    assert result.favourable_tackles.count == favourable

    assert result.unfavourable_tackles.count == unfavourable

    assert result.unknown_tackle_outcomes.count == unknown

    if unknown:
        assert result.favourable_tackle_pct is None
    else:
        assert result.favourable_tackle_pct == pytest.approx(favourable * 100.0)


# TEST 6
def test_handles_incomplete_tackle_outcomes():
    events = [
        make_tackle("tackle-1", "Won"),
        make_tackle("tackle-2", "Lost Out"),
        make_tackle("tackle-3", None),
    ]

    result = calculate_defensive_stats(events)

    assert result.tackles.count == 3
    assert result.favourable_tackles.count == 1
    assert result.unfavourable_tackles.count == 1
    assert result.unknown_tackle_outcomes.count == 1

    assert result.favourable_tackle_pct is None


# TEST 7
def test_excludes_non_tackle_duels():
    events = [
        make_event(
            "duel-1",
            "Duel",
            {
                "duel": {
                    "type": {
                        "name": "Aerial Lost",
                    },
                },
            },
        ),
        make_tackle(
            "tackle-1",
            "Won",
        ),
    ]

    result = calculate_defensive_stats(events)

    assert result.tackles.count == 1

    assert result.tackles.event_ids == ("tackle-1",)


# TEST 8
def test_ball_recovery_classification():
    events = [
        make_event(
            "recovery-1",
            "Ball Recovery",
        ),
        make_event(
            "recovery-2",
            "Ball Recovery",
            {
                "ball_recovery": {
                    "recovery_failure": False,
                },
            },
        ),
        make_event(
            "recovery-3",
            "Ball Recovery",
            {
                "ball_recovery": {
                    "recovery_failure": True,
                },
            },
        ),
    ]

    result = calculate_defensive_stats(events)

    assert result.ball_recoveries.count == 2
    assert result.failed_recoveries.count == 1

    assert result.ball_recoveries.event_ids == (
        "recovery-1",
        "recovery-2",
    )

    assert result.failed_recoveries.event_ids == ("recovery-3",)


# TEST 9
def test_handles_empty_events():
    result = calculate_defensive_stats([])

    metrics = [
        result.pressures,
        result.high_pressures,
        result.counterpressures,
        result.pressures_without_location,
        result.tackles,
        result.favourable_tackles,
        result.unfavourable_tackles,
        result.unknown_tackle_outcomes,
        result.interceptions,
        result.ball_recoveries,
        result.failed_recoveries,
        result.clearances,
        result.block_events,
    ]

    for metric in metrics:
        assert metric.count == 0
        assert metric.event_ids == ()

    assert result.favourable_tackle_pct is None


# TEST 10
def test_excludes_ineligible_events():
    events = [
        make_event(
            "pressure-1",
            "Pressure",
            period=1,
        ),
        make_event(
            "pressure-2",
            "Pressure",
            period=4,
        ),
        make_event(
            "pressure-3",
            "Pressure",
            period=5,
        ),
        make_event(
            "pass-1",
            "Pass",
            {
                "under_pressure": True,
            },
        ),
        make_event(
            "shot-1",
            "Shot",
        ),
    ]

    result = calculate_defensive_stats(events)

    assert result.pressures.count == 2

    assert result.pressures.event_ids == (
        "pressure-1",
        "pressure-2",
    )


# TEST 11
def test_preserves_defensive_evidence():
    events = [
        make_event(
            "pressure-1",
            "Pressure",
            {
                "location": [85, 40],
                "counterpress": True,
            },
        ),
        make_event(
            "pressure-2",
            "Pressure",
            {
                "location": [50, 40],
            },
        ),
        make_tackle(
            "tackle-1",
            "Won",
        ),
        make_tackle(
            "tackle-2",
            "Lost Out",
        ),
    ]

    result = calculate_defensive_stats(events)

    assert result.pressures.event_ids == (
        "pressure-1",
        "pressure-2",
    )

    assert result.high_pressures.event_ids == ("pressure-1",)

    assert result.counterpressures.event_ids == ("pressure-1",)

    assert result.tackles.event_ids == (
        "tackle-1",
        "tackle-2",
    )

    assert result.favourable_tackles.event_ids == ("tackle-1",)

    assert result.unfavourable_tackles.event_ids == ("tackle-2",)


# TEST 12
@pytest.mark.parametrize(
    "event_type, payload_name",
    [
        ("Duel", "duel"),
        ("Ball Recovery", "ball_recovery"),
    ],
)
def test_rejects_invalid_defensive_payload(
    event_type,
    payload_name,
):
    events = [
        make_event(
            "invalid-1",
            event_type,
            {
                payload_name: "invalid",
            },
        )
    ]

    with pytest.raises(
        ValueError,
        match=f"Invalid {payload_name} payload",
    ):
        calculate_defensive_stats(events)


# TEST 13
def test_get_team_defensive_stats(
    defensive_session,
):
    result = get_team_defensive_stats(
        defensive_session,
        match_id=7001,
        team_id=10,
    )

    assert result.pressures.count == 2
    assert result.high_pressures.count == 1

    assert result.pressures.event_ids == (
        "home-pressure-1",
        "home-pressure-2",
    )

    assert result.high_pressures.event_ids == ("home-pressure-1",)

    away_result = get_team_defensive_stats(
        defensive_session,
        match_id=7001,
        team_id=20,
    )

    assert away_result.pressures.count == 1
    assert away_result.high_pressures.count == 1

    assert away_result.pressures.event_ids == ("away-pressure-1",)


# TEST 14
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
def test_rejects_invalid_defensive_scope(
    defensive_session,
    match_id,
    team_id,
    error_message,
):
    with pytest.raises(
        ValueError,
        match=error_message,
    ):
        get_team_defensive_stats(
            defensive_session,
            match_id,
            team_id,
        )
