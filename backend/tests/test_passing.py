from datetime import date

import pytest

from app.analytics.passing import (
    calculate_passing_stats,
    classify_pass_direction,
    classify_pass_outcome,
    get_team_passing_stats,
)

from app.database.models import (
    CompetitionSeason,
    Event,
    Match,
    Team,
)

@pytest.fixture
def passing_session(session_factory):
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

            session.add_all([
                Team(
                    team_id=10,
                    team_name="Team A",
                ),
                Team(
                    team_id=20,
                    team_name="Team B",
                ),
            ])

            session.flush()

            session.add(
                Match(
                    match_id=7001,
                    competition_id=100,
                    season_id=200,
                    home_team_id=10,
                    away_team_id=20,
                    match_date=date(2026, 1, 1),
                    home_score=0,
                    away_score=0,
                    raw_data={},
                )
            )

            session.flush()

            home_pass = make_pass(
                "home-pass",
                start=[40, 30],
                end=[60, 30],
            )

            away_pass = make_pass(
                "away-pass",
            )

            away_pass.team_id = 20
            away_pass.event_index = 2

            session.add_all([
                home_pass,
                away_pass,
            ])

        yield session

def make_pass(
    event_id: str,
    outcome: str | None = None,
    start: list | None = None,
    end: list | None = None,
    length: float | None = 20.0,
    shot_assist: bool = False,
    goal_assist: bool = False,
    period: int = 1,
) -> Event:

    pass_data = {}

    if outcome is not None:
        pass_data["outcome"] = {
            "name": outcome,
        }

    if length is not None:
        pass_data["length"] = length

    if end is not None:
        pass_data["end_location"] = end

    if shot_assist:
        pass_data["shot_assist"] = True

    if goal_assist:
        pass_data["goal_assist"] = True

    return Event(
        event_id=event_id,
        match_id=7001,
        team_id=10,
        player_id=None,
        event_index=1,
        event_type="Pass",
        period=period,
        minute=10,
        second=0,
        raw_data={
            "location": start,
            "pass": pass_data,
        },
    )

# TEST 1
def test_calculate_passing_stats():
    events = [
        make_pass(
            "pass-1",
            start=[40, 30],
            end=[60, 30],
            length=20.0,
            shot_assist=True,
        ),
        make_pass(
            "pass-2",
            start=[60, 30],
            end=[50, 30],
            length=10.0,
        ),
        make_pass(
            "pass-3",
            outcome="Incomplete",
            start=[50, 20],
            end=[50, 40],
            length=20.0,
        ),
        make_pass(
            "pass-4",
            start=[70, 40],
            end=[100, 40],
            length=30.0,
            goal_assist=True,
        ),
    ]

    result = calculate_passing_stats(events)

    assert result.total_passes == 4
    assert result.completed_passes == 3
    assert result.incomplete_passes == 1
    assert result.unknown_outcomes == 0

    assert result.pass_accuracy_pct == pytest.approx(
        75.0
    )

    assert result.forward_passes == 2
    assert result.backward_passes == 1
    assert result.lateral_passes == 1

    assert result.average_pass_length_yards == pytest.approx(
        20.0
    )

    assert result.key_passes == 1
    assert result.goal_assists == 1
    assert result.chance_creating_passes == 2

    assert result.chance_creating_event_ids == (
        "pass-1",
        "pass-4",
    )

    assert result.pass_event_ids == (
        "pass-1",
        "pass-2",
        "pass-3",
        "pass-4",
    )

# TEST 2
@pytest.mark.parametrize(
    "outcome, expected",
    [
        (None, "completed"),
        ("Incomplete", "incomplete"),
        ("Out", "incomplete"),
        ("Pass Offside", "incomplete"),
        ("Injury Clearance", "incomplete"),
        ("Unknown", "unknown"),
    ],
)
def test_classify_pass_outcome(
    outcome,
    expected,
):
    event = make_pass(
        "pass-1",
        outcome=outcome,
    )

    result = classify_pass_outcome(
        event.raw_data["pass"]
    )

    assert result == expected

# TEST 3
@pytest.mark.parametrize(
    "start, end, expected",
    [
        ([40, 30], [80, 30], "forward"),
        ([80, 30], [40, 30], "backward"),
        ([50, 10], [50, 60], "lateral"),
        ([50, 10], [51, 60], "lateral"),
        ([50, 10], [49, 60], "lateral"),
        (None, [80, 30], None),
    ],
)
def test_classify_pass_direction(
    start,
    end,
    expected,
):
    assert (
        classify_pass_direction(
            start,
            end,
        )
        == expected
    )

# TEST 4
def test_handles_unknown_outcomes():
    events = [
        make_pass("pass-1"),
        make_pass(
            "pass-2",
            outcome="Unknown",
        ),
    ]

    result = calculate_passing_stats(events)

    assert result.total_passes == 2
    assert result.completed_passes == 1
    assert result.incomplete_passes == 0
    assert result.unknown_outcomes == 1

    assert result.pass_accuracy_pct is None

# TEST 5
def test_handles_zero_passes():
    result = calculate_passing_stats([])

    assert result.total_passes == 0
    assert result.completed_passes == 0
    assert result.incomplete_passes == 0

    assert result.pass_accuracy_pct is None
    assert result.average_pass_length_yards is None

    assert result.pass_event_ids == ()

# TEST 6
def test_handles_missing_pass_length():
    events = [
        make_pass(
            "pass-1",
            length=20.0,
        ),
        make_pass(
            "pass-2",
            length=None,
        ),
    ]

    result = calculate_passing_stats(events)

    assert result.passes_with_length == 1
    assert result.passes_without_length == 1

    assert result.average_pass_length_yards is None

# TEST 7
@pytest.mark.parametrize(
    "invalid_length",
    [
        -10.0,
        float("nan"),
        float("inf"),
        True,
    ],
)
def test_rejects_invalid_pass_length(
    invalid_length,
):
    events = [
        make_pass(
            "pass-1",
            length=invalid_length,
        ),
    ]

    with pytest.raises(
        ValueError,
        match="Invalid pass length",
    ):
        calculate_passing_stats(events)

# TEST 8
def test_rejects_invalid_pass_outcome():
    with pytest.raises(
        ValueError,
        match="Invalid pass outcome",
    ):
        classify_pass_outcome({
            "outcome": {
                "name": "Invalid Outcome",
            }
        })

# TEST 9
def test_excludes_ineligible_events():
    valid_pass = make_pass("pass-1")

    shootout_pass = make_pass(
        "pass-2",
        period=5,
    )

    non_pass = Event(
        event_id="shot-1",
        match_id=7001,
        team_id=10,
        event_type="Shot",
        period=1,
        raw_data={},
    )

    result = calculate_passing_stats([
        valid_pass,
        shootout_pass,
        non_pass,
    ])

    assert result.total_passes == 1
    assert result.pass_event_ids == ("pass-1",)

# TEST 10
def test_chance_creation_is_not_double_counted():
    events = [
        make_pass(
            "pass-1",
            shot_assist=True,
            goal_assist=True,
        ),
    ]

    result = calculate_passing_stats(events)

    assert result.key_passes == 0
    assert result.goal_assists == 1
    assert result.chance_creating_passes == 1

    assert result.chance_creating_event_ids == (
        "pass-1",
    )

#TEST 11
def test_get_team_passing_stats(
    passing_session,
):
    result = get_team_passing_stats(
        passing_session,
        match_id=7001,
        team_id=10,
    )

    assert result.total_passes == 1
    assert result.completed_passes == 1

    assert result.pass_accuracy_pct == pytest.approx(
        100.0
    )

    assert result.forward_passes == 1
    assert result.pass_event_ids == (
        "home-pass",
    )

#TEST 12.
def test_passing_stats_unknown_match(
    passing_session,
):
    with pytest.raises(
        ValueError,
        match="Match 9999 not found",
    ):
        get_team_passing_stats(
            passing_session,
            match_id=9999,
            team_id=10,
        )

#TEST 13
def test_passing_stats_invalid_team(
    passing_session,
):
    with pytest.raises(
        ValueError,
        match="Team 999 did not participate",
    ):
        get_team_passing_stats(
            passing_session,
            match_id=7001,
            team_id=999,
        )

# TEST 14
def test_handles_missing_pass_direction():
    events = [
        make_pass(
            "pass-1",
            start=[40, 30],
            end=[80, 30],
        ),
        make_pass(
            "pass-2",
            start=[50, 40],
            end=None,
        ),
    ]

    result = calculate_passing_stats(events)

    assert result.total_passes == 2

    assert result.forward_passes == 1

    assert result.passes_without_direction == 1

    assert result.pass_event_ids == (
        "pass-1",
        "pass-2",
    )
    
# TEST 15
def test_zero_pass_length_is_valid():
    events = [
        make_pass(
            "pass-1",
            length=0.0,
        ),
    ]

    result = calculate_passing_stats(events)

    assert result.average_pass_length_yards == pytest.approx(
        0.0
    )

    assert result.passes_with_length == 1

    assert result.passes_without_length == 0
    
# TEST 16
def test_includes_extra_time_passes():
    events = [
        make_pass(
            "pass-1",
            period=1,
        ),
        make_pass(
            "pass-2",
            period=3,
        ),
        make_pass(
            "pass-3",
            period=4,
        ),
        make_pass(
            "pass-4",
            period=5,
        ),
    ]

    result = calculate_passing_stats(events)

    assert result.total_passes == 3

    assert result.pass_event_ids == (
        "pass-1",
        "pass-2",
        "pass-3",
    )
