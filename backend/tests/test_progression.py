from datetime import date

import pytest

from app.analytics.progression import (
    calculate_progression_stats,
    get_team_progression_stats,
)

from app.database.models import (
    CompetitionSeason,
    Event,
    Match,
    Team,
)


def make_movement(
    event_id: str,
    event_type: str = "Pass",
    start: list | None = None,
    end: list | None = None,
    outcome: str | None = None,
    period: int = 1,
) -> Event:

    payload = {}

    if end is not None:
        payload["end_location"] = end

    if outcome is not None:
        payload["outcome"] = {
            "name": outcome,
        }

    return Event(
        event_id=event_id,
        match_id=7001,
        team_id=10,
        player_id=None,
        event_index=1,
        event_type=event_type,
        period=period,
        minute=10,
        second=0,
        raw_data={
            "location": start,
            event_type.lower(): payload,
        },
    )


@pytest.fixture
def progression_session(session_factory):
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
                    home_score=0,
                    away_score=0,
                    raw_data={},
                )
            )

            session.flush()

            home_pass = make_movement(
                "home-pass",
                start=[50, 40],
                end=[80, 40],
            )

            home_carry = make_movement(
                "home-carry",
                event_type="Carry",
                start=[80, 40],
                end=[105, 40],
            )

            home_carry.event_index = 2

            away_pass = make_movement(
                "away-pass",
                start=[40, 40],
                end=[90, 40],
            )

            away_pass.team_id = 20
            away_pass.event_index = 3

            session.add_all(
                [
                    home_pass,
                    home_carry,
                    away_pass,
                ]
            )

        yield session


# TEST 1
def test_calculate_progression_stats():
    events = [
        make_movement(
            "pass-1",
            start=[50, 40],
            end=[80, 40],
        ),
        make_movement(
            "pass-2",
            start=[100, 10],
            end=[105, 20],
        ),
        make_movement(
            "pass-3",
            start=[80, 40],
            end=[60, 40],
        ),
        make_movement(
            "carry-1",
            event_type="Carry",
            start=[75, 40],
            end=[105, 40],
        ),
    ]

    result = calculate_progression_stats(events)

    assert result.passes.eligible_actions == 3
    assert result.passes.progressive_actions == 1
    assert result.passes.final_third_entries == 1
    assert result.passes.penalty_area_entries == 1

    assert result.passes.observed_forward_distance_units == pytest.approx(35.0)

    assert result.carries.eligible_actions == 1
    assert result.carries.progressive_actions == 1
    assert result.carries.final_third_entries == 1
    assert result.carries.penalty_area_entries == 1

    assert result.carries.observed_forward_distance_units == pytest.approx(30.0)

    assert result.passes.progressive_event_ids == ("pass-1",)


# TEST 2
@pytest.mark.parametrize(
    "start_x, end_x, expected",
    [
        (40, 49.9, 0),
        (40, 50, 1),
        (40, 70, 1),
        (70, 40, 0),
    ],
)
def test_progression_threshold(
    start_x,
    end_x,
    expected,
):
    events = [
        make_movement(
            "pass-1",
            start=[start_x, 40],
            end=[end_x, 40],
        )
    ]

    result = calculate_progression_stats(events)

    assert result.passes.progressive_actions == expected


# TEST 3
@pytest.mark.parametrize(
    "start_x, end_x, expected",
    [
        (70, 80, 1),
        (60, 100, 1),
        (85, 110, 0),
        (90, 70, 0),
    ],
)
def test_final_third_entries(
    start_x,
    end_x,
    expected,
):
    events = [
        make_movement(
            "pass-1",
            start=[start_x, 40],
            end=[end_x, 40],
        )
    ]

    result = calculate_progression_stats(events)

    assert result.passes.final_third_entries == expected


# TEST 4
@pytest.mark.parametrize(
    "start, end, expected",
    [
        ([90, 40], [105, 40], 1),
        ([100, 10], [110, 10], 0),
        ([105, 40], [115, 40], 0),
        ([90, 40], [102, 18], 1),
        ([90, 40], [102, 62], 1),
    ],
)
def test_penalty_area_entries(
    start,
    end,
    expected,
):
    events = [
        make_movement(
            "pass-1",
            start=start,
            end=end,
        )
    ]

    result = calculate_progression_stats(events)

    assert result.passes.penalty_area_entries == expected


# TEST 5
def test_excludes_unsuccessful_passes():
    events = [
        make_movement(
            "pass-1",
            start=[40, 40],
            end=[100, 40],
        ),
        make_movement(
            "pass-2",
            start=[40, 40],
            end=[100, 40],
            outcome="Incomplete",
        ),
        make_movement(
            "pass-3",
            start=[40, 40],
            end=[100, 40],
            outcome="Unknown",
        ),
    ]

    result = calculate_progression_stats(events)

    assert result.passes.eligible_actions == 1
    assert result.passes.progressive_actions == 1

    assert result.incomplete_passes == 1
    assert result.unknown_pass_outcomes == 1

    assert result.passes.progressive_event_ids == ("pass-1",)


# TEST 6
def test_handles_unusable_coordinates():
    events = [
        make_movement(
            "pass-1",
            start=[40, 40],
            end=[60, 40],
        ),
        make_movement(
            "pass-2",
            start=[40, 40],
            end=None,
        ),
        make_movement(
            "pass-3",
            start=[40, 40],
            end=[125, 40],
        ),
    ]

    result = calculate_progression_stats(events)

    assert result.passes.eligible_actions == 3

    assert result.passes.actions_with_usable_location == 1

    assert result.passes.actions_without_usable_location == 2

    assert result.passes.progressive_actions == 1

    assert result.passes.observed_forward_distance_units == pytest.approx(20.0)


# TEST 7
def test_excludes_ineligible_events():
    events = [
        make_movement(
            "pass-1",
            start=[40, 40],
            end=[60, 40],
            period=3,
        ),
        make_movement(
            "pass-2",
            start=[40, 40],
            end=[60, 40],
            period=5,
        ),
        Event(
            event_id="shot-1",
            event_type="Shot",
            period=1,
            raw_data={},
        ),
    ]

    result = calculate_progression_stats(events)

    assert result.passes.eligible_actions == 1

    assert result.passes.progressive_event_ids == ("pass-1",)


# TEST 8
def test_rejects_invalid_movement_payload():
    event = Event(
        event_id="pass-1",
        event_type="Pass",
        period=1,
        raw_data={},
    )

    with pytest.raises(
        ValueError,
        match="Invalid movement payload",
    ):
        calculate_progression_stats([event])


# TEST 9
def test_handles_empty_events():
    result = calculate_progression_stats([])

    assert result.passes.eligible_actions == 0
    assert result.carries.eligible_actions == 0

    assert result.passes.progressive_actions == 0
    assert result.carries.progressive_actions == 0

    assert result.passes.observed_forward_distance_units == 0.0

    assert result.passes.progressive_event_ids == ()
    assert result.carries.progressive_event_ids == ()


# TEST 10
def test_get_team_progression_stats(
    progression_session,
):
    result = get_team_progression_stats(
        progression_session,
        match_id=7001,
        team_id=10,
    )

    assert result.passes.progressive_actions == 1
    assert result.carries.progressive_actions == 1

    assert result.passes.final_third_entries == 1
    assert result.carries.penalty_area_entries == 1

    assert result.passes.progressive_event_ids == ("home-pass",)

    assert result.carries.progressive_event_ids == ("home-carry",)


# TEST 11 & 12
@pytest.mark.parametrize(
    "match_id, team_id, error_message",
    [
        (9999, 10, "Match 9999 not found"),
        (7001, 999, "Team 999 did not participate"),
    ],
)
def test_rejects_invalid_progression_scope(
    progression_session,
    match_id,
    team_id,
    error_message,
):
    with pytest.raises(
        ValueError,
        match=error_message,
    ):
        get_team_progression_stats(
            progression_session,
            match_id,
            team_id,
        )


# TEST 13
def test_progressive_pass_without_final_third_entry():
    events = [
        make_movement(
            "pass-1",
            start=[20, 40],
            end=[40, 40],
        )
    ]

    result = calculate_progression_stats(events)

    assert result.passes.progressive_actions == 1
    assert result.passes.final_third_entries == 0
    assert result.passes.penalty_area_entries == 0

    assert result.passes.observed_forward_distance_units == pytest.approx(20.0)


# TEST 14
def test_penalty_area_entry_without_progression():
    events = [
        make_movement(
            "pass-1",
            start=[100, 10],
            end=[105, 20],
        )
    ]

    result = calculate_progression_stats(events)

    assert result.passes.progressive_actions == 0
    assert result.passes.final_third_entries == 0
    assert result.passes.penalty_area_entries == 1

    assert result.passes.observed_forward_distance_units == pytest.approx(5.0)


# TEST 15
def test_preserves_progression_evidence():
    events = [
        make_movement(
            "pass-1",
            start=[50, 40],
            end=[80, 40],
        ),
        make_movement(
            "pass-2",
            start=[85, 40],
            end=[110, 40],
        ),
        make_movement(
            "pass-3",
            start=[50, 40],
            end=[45, 40],
        ),
    ]

    result = calculate_progression_stats(events)

    assert result.passes.progressive_event_ids == (
        "pass-1",
        "pass-2",
    )

    assert result.passes.final_third_entry_event_ids == ("pass-1",)

    assert result.passes.penalty_area_entry_event_ids == ("pass-2",)
