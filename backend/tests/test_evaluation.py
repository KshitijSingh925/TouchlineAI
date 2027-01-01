from dataclasses import replace
from datetime import date

import pytest

from app.analytics.evaluation import (
    evaluate_match,
    evaluate_match_report,
)
from app.analytics.match import calculate_match_stats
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
    period: int = 1,
    event_index: int = 1,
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


def make_match() -> Match:
    return Match(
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


@pytest.fixture
def evaluation_events():
    return [
        make_event(
            "home-shot",
            "Shot",
            {
                "shot": {
                    "outcome": {"name": "Goal"},
                    "statsbomb_xg": 0.40,
                },
            },
            event_index=1,
        ),
        make_event(
            "home-pass",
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
            player_id=102,
            event_index=2,
        ),
        make_event(
            "home-pressure",
            "Pressure",
            {
                "location": [90, 40],
                "counterpress": True,
            },
            event_index=3,
        ),
        make_event(
            "home-clearance",
            "Clearance",
            player_id=None,
            event_index=4,
        ),
        make_event(
            "away-shot",
            "Shot",
            {
                "shot": {
                    "outcome": {"name": "Saved"},
                },
            },
            team_id=20,
            player_id=201,
            event_index=5,
        ),
        make_event(
            "away-tackle",
            "Duel",
            {
                "duel": {
                    "type": {"name": "Tackle"},
                    "outcome": {"name": "Won"},
                },
            },
            team_id=20,
            player_id=201,
            event_index=6,
        ),
        make_event(
            "unassigned",
            "Half Start",
            team_id=None,
            player_id=None,
            event_index=7,
        ),
        make_event(
            "shootout-shot",
            "Shot",
            {
                "shot": {
                    "outcome": {"name": "Goal"},
                    "statsbomb_xg": 0.75,
                },
            },
            period=5,
            event_index=8,
        ),
    ]


@pytest.fixture
def valid_report(evaluation_events):
    return calculate_match_stats(
        evaluation_events,
        match_id=7001,
        home_team_id=10,
        away_team_id=20,
        home_score=2,
        away_score=1,
    )


def failed_names(evaluation):
    return {check.name for check in evaluation.failed_checks}


# Test 1 — Valid analytics reports pass evaluation


def test_accepts_valid_match_report(
    valid_report,
    evaluation_events,
):
    evaluation = evaluate_match_report(
        valid_report,
        evaluation_events,
        match=make_match(),
    )

    assert evaluation.is_valid is True
    assert evaluation.total_checks > 0

    assert evaluation.failed_count == 0

    assert evaluation.passed_count == evaluation.total_checks

    assert evaluation.failed_checks == ()


# Test 2 — Detect incorrect shooting statistics


def test_detects_incorrect_shot_count(
    valid_report,
    evaluation_events,
):
    corrupted_shooting = replace(
        valid_report.home.shooting,
        total_shots=99,
    )

    corrupted_home = replace(
        valid_report.home,
        shooting=corrupted_shooting,
    )

    corrupted_report = replace(
        valid_report,
        home=corrupted_home,
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
    )

    assert evaluation.is_valid is False

    assert "home.shooting.total_shots" in failed_names(evaluation)


# Understanding dataclasses.replace()
#
# Frozen dataclasses are immutable.
# Instead of modifying an existing object, replace()
# creates a new instance with the specified field changed.
#
# Example:
#
# replace(
#     valid_report.home.shooting,
#     total_shots=99,
# )


# Tests 3–4 — Detect incorrect and missing expected goals


@pytest.mark.parametrize(
    "side, incorrect_xg",
    [
        ("home", 0.95),
        ("away", 0.0),
    ],
)
def test_detects_incorrect_expected_goals(
    valid_report,
    evaluation_events,
    side,
    incorrect_xg,
):
    team = getattr(
        valid_report,
        side,
    )

    corrupted_shooting = replace(
        team.shooting,
        expected_goals=incorrect_xg,
    )

    corrupted_team = replace(
        team,
        shooting=corrupted_shooting,
    )

    corrupted_report = replace(
        valid_report,
        **{side: corrupted_team},
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
    )

    assert evaluation.is_valid is False

    assert f"{side}.shooting.expected_goals" in failed_names(evaluation)


# Test 5 — Detect percentages outside valid bounds


def test_detects_invalid_percentage(
    valid_report,
    evaluation_events,
):
    corrupted_report = replace(
        valid_report,
        home=replace(
            valid_report.home,
            shooting=replace(
                valid_report.home.shooting,
                shooting_accuracy_pct=120.0,
            ),
        ),
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
    )

    assert evaluation.is_valid is False

    assert "home.shooting.shooting_accuracy_pct.range" in failed_names(evaluation)


# Test 6 — Detect incorrect player evidence


def test_detects_player_evidence_leakage(
    valid_report,
    evaluation_events,
):
    original_player = valid_report.home.players[0]

    corrupted_player = replace(
        original_player,
        observed_event_ids=(
            *original_player.observed_event_ids,
            "away-shot",
        ),
    )

    corrupted_home = replace(
        valid_report.home,
        players=(
            corrupted_player,
            *valid_report.home.players[1:],
        ),
    )

    corrupted_report = replace(
        valid_report,
        home=corrupted_home,
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
    )

    assert evaluation.is_valid is False

    assert "home.player.101.observed_event_ids" in failed_names(evaluation)


# Test 7 — Detect missing player profiles


def test_detects_missing_player_profile(
    valid_report,
    evaluation_events,
):
    corrupted_report = replace(
        valid_report,
        home=replace(
            valid_report.home,
            players=valid_report.home.players[:1],
        ),
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
    )

    assert evaluation.is_valid is False

    assert "home.player_ids" in failed_names(evaluation)

    assert "home.player_event_reconciliation" in failed_names(evaluation)


# Test 8 — Detect incorrect defensive evidence


def test_detects_incorrect_defensive_evidence(
    valid_report,
    evaluation_events,
):
    corrupted_pressures = replace(
        valid_report.home.defending.pressures,
        event_ids=("away-shot",),
    )

    corrupted_report = replace(
        valid_report,
        home=replace(
            valid_report.home,
            defending=replace(
                valid_report.home.defending,
                pressures=corrupted_pressures,
            ),
        ),
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
    )

    assert evaluation.is_valid is False

    assert "home.defending.pressures.event_ids" in failed_names(evaluation)


# Test 9 — Detect progression count inconsistencies


def test_detects_progression_inconsistency(
    valid_report,
    evaluation_events,
):
    corrupted_passes = replace(
        valid_report.home.progression.passes,
        progressive_actions=10,
    )

    corrupted_report = replace(
        valid_report,
        home=replace(
            valid_report.home,
            progression=replace(
                valid_report.home.progression,
                passes=corrupted_passes,
            ),
        ),
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
    )

    assert evaluation.is_valid is False

    assert "home.progression.passes.progressive_actions" in failed_names(evaluation)


# Test 10 — Detect duplicate raw events


def test_detects_duplicate_events(
    valid_report,
    evaluation_events,
):
    duplicated_events = [
        *evaluation_events,
        evaluation_events[0],
    ]

    evaluation = evaluate_match_report(
        valid_report,
        duplicated_events,
    )

    assert evaluation.is_valid is False

    assert "match.events.unique_ids" in failed_names(evaluation)


# Test 11 — Detect missing unassigned evidence


def test_detects_missing_unassigned_events(
    valid_report,
    evaluation_events,
):
    corrupted_report = replace(
        valid_report,
        unassigned_event_ids=(),
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
    )

    assert evaluation.is_valid is False

    assert "match.unassigned_event_ids" in failed_names(evaluation)

    assert "match.observed_event_count" in failed_names(evaluation)


# Test 12 — Detect events from a different match


def test_detects_foreign_match_events(
    valid_report,
    evaluation_events,
):
    foreign_event = make_event(
        "foreign-pressure",
        "Pressure",
        match_id=7002,
    )

    evaluation = evaluate_match_report(
        valid_report,
        [
            *evaluation_events,
            foreign_event,
        ],
    )

    assert evaluation.is_valid is False

    assert "match.events.match_scope" in failed_names(evaluation)


# Test 13 — Detect incorrect match metadata


def test_detects_incorrect_match_score(
    valid_report,
    evaluation_events,
):
    corrupted_report = replace(
        valid_report,
        home_score=99,
    )

    evaluation = evaluate_match_report(
        corrupted_report,
        evaluation_events,
        match=make_match(),
    )

    assert evaluation.is_valid is False

    assert "match.home_score" in failed_names(evaluation)


# ============================================================
# 3.7.9 — Database Integration Tests
# ============================================================


# Database fixture


@pytest.fixture
def evaluation_session(
    session_factory,
    evaluation_events,
):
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

        session.add(make_match())
        session.flush()

        session.add_all(evaluation_events)
        session.commit()

        yield session


# Test 14 — Complete database evaluation


def test_evaluate_match_from_database(
    evaluation_session,
):
    result = evaluate_match(
        evaluation_session,
        match_id=7001,
    )

    assert result.match_id == 7001
    assert result.is_valid is True
    assert result.failed_count == 0
    assert result.total_checks > 0


# Test 15 — Unknown match validation


def test_rejects_unknown_match(
    evaluation_session,
):
    with pytest.raises(
        ValueError,
        match="Match 9999 not found",
    ):
        evaluate_match(
            evaluation_session,
            match_id=9999,
        )
