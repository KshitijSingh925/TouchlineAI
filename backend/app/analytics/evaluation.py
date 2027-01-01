from dataclasses import dataclass, fields, is_dataclass
from math import fsum, isclose

from sqlalchemy.orm import Session

from app.analytics.common import MATCH_PLAY_PERIODS
from app.analytics.match import (
    MatchStats,
    TeamMatchStats,
    get_match_stats,
)
from app.analytics.passing import calculate_passing_stats
from app.analytics.player import PlayerMatchStats
from app.analytics.progression import get_location
from app.database.models import Event, Match
from app.database.repositories.events import get_match_events
from app.database.repositories.matches import get_match


@dataclass(frozen=True)
class EvaluationCheck:
    name: str
    passed: bool
    detail: str = ""


@dataclass(frozen=True)
class EvaluationReport:
    match_id: int
    checks: tuple[EvaluationCheck, ...]

    @property
    def total_checks(self) -> int:
        return len(self.checks)

    @property
    def passed_count(self) -> int:
        return sum(check.passed for check in self.checks)

    @property
    def failed_count(self) -> int:
        return self.total_checks - self.passed_count

    @property
    def failed_checks(self) -> tuple[EvaluationCheck, ...]:
        return tuple(check for check in self.checks if not check.passed)

    @property
    def is_valid(self) -> bool:
        return self.total_checks > 0 and self.failed_count == 0


class AnalyticsEvaluator:
    def __init__(self) -> None:
        self.checks: list[EvaluationCheck] = []

    def check(
        self,
        name: str,
        condition: bool,
        detail: str = "",
    ) -> None:
        self.checks.append(
            EvaluationCheck(
                name=name,
                passed=condition,
                detail="" if condition else detail,
            )
        )

    def check_equal(
        self,
        name: str,
        actual,
        expected,
    ) -> None:
        self.check(
            name,
            actual == expected,
            (f"Expected {expected!r}, received {actual!r}"),
        )

    def check_number(
        self,
        name: str,
        actual: float | None,
        expected: float | None,
    ) -> None:
        if actual is None or expected is None:
            passed = actual is None and expected is None

        else:
            passed = isclose(
                actual,
                expected,
                rel_tol=1e-9,
                abs_tol=1e-9,
            )

        self.check(
            name,
            passed,
            (f"Expected {expected!r}, received {actual!r}"),
        )

    def check_evidence(
        self,
        prefix: str,
        metrics,
        events: list[Event],
    ) -> None:
        valid_ids = {event.event_id for event in events}

        self._inspect_fields(
            prefix,
            metrics,
            valid_ids,
        )

    def _inspect_fields(
        self,
        prefix: str,
        metrics,
        valid_ids: set[str],
    ) -> None:
        for field in fields(metrics):
            value = getattr(
                metrics,
                field.name,
            )

            name = f"{prefix}.{field.name}"

            if field.name == "event_ids" or field.name.endswith("_event_ids"):
                evidence_ids = set(value)

                self.check(
                    f"{name}.unique",
                    len(value) == len(evidence_ids),
                    "Duplicate evidence identifiers",
                )

                self.check(
                    f"{name}.scope",
                    evidence_ids.issubset(valid_ids),
                    (
                        "Unexpected evidence identifiers: "
                        f"{sorted(evidence_ids - valid_ids)}"
                    ),
                )

            elif is_dataclass(value):
                self._inspect_fields(
                    name,
                    value,
                    valid_ids,
                )

            elif field.name.endswith("_pct"):
                self.check(
                    f"{name}.range",
                    (
                        value is None
                        or (
                            isinstance(value, (int, float))
                            and not isinstance(value, bool)
                            and 0 <= value <= 100
                        )
                    ),
                    "Percentage must be between 0 and 100",
                )

    def build_report(
        self,
        match_id: int,
    ) -> EvaluationReport:
        return EvaluationReport(
            match_id=match_id,
            checks=tuple(self.checks),
        )


def calculate_expected_percentage(
    numerator: int,
    denominator: int,
) -> float | None:
    if denominator == 0:
        return None

    return numerator / denominator * 100


def event_ids(
    events: list[Event],
) -> tuple[str, ...]:
    return tuple(event.event_id for event in events)


def events_of_type(
    events: list[Event],
    event_type: str,
) -> list[Event]:
    return [event for event in events if event.event_type == event_type]


def evaluate_shooting(
    evaluator: AnalyticsEvaluator,
    prefix: str,
    profile: TeamMatchStats | PlayerMatchStats,
    events: list[Event],
) -> None:
    stats = profile.shooting

    shots = events_of_type(
        events,
        "Shot",
    )

    outcomes = [event.raw_data["shot"]["outcome"]["name"] for event in shots]

    goals = outcomes.count("Goal")

    on_target = sum(
        outcome
        in {
            "Goal",
            "Saved",
            "Saved To Post",
        }
        for outcome in outcomes
    )

    xg_values = [event.raw_data["shot"].get("statsbomb_xg") for event in shots]

    known_xg = [value for value in xg_values if value is not None]

    missing_xg_count = len(shots) - len(known_xg)

    expected_goals = fsum(known_xg) if missing_xg_count == 0 else None

    evaluator.check_equal(
        f"{prefix}.total_shots",
        stats.total_shots,
        len(shots),
    )

    evaluator.check_equal(
        f"{prefix}.goals_from_shots",
        stats.goals_from_shots,
        goals,
    )

    evaluator.check_equal(
        f"{prefix}.shots_on_target",
        stats.shots_on_target,
        on_target,
    )

    evaluator.check_equal(
        f"{prefix}.shot_event_ids",
        stats.shot_event_ids,
        event_ids(shots),
    )

    evaluator.check_equal(
        f"{prefix}.shots_with_xg",
        stats.shots_with_xg,
        len(known_xg),
    )

    evaluator.check_equal(
        f"{prefix}.shots_without_xg",
        stats.shots_without_xg,
        missing_xg_count,
    )

    evaluator.check_number(
        f"{prefix}.expected_goals",
        stats.expected_goals,
        expected_goals,
    )

    evaluator.check_number(
        f"{prefix}.shooting_accuracy_pct",
        stats.shooting_accuracy_pct,
        calculate_expected_percentage(
            on_target,
            len(shots),
        ),
    )

    evaluator.check_number(
        f"{prefix}.conversion_rate_pct",
        stats.conversion_rate_pct,
        calculate_expected_percentage(
            goals,
            len(shots),
        ),
    )

    expected_xg_per_shot = (
        expected_goals / len(shots) if expected_goals is not None and shots else None
    )

    evaluator.check_number(
        f"{prefix}.xg_per_shot",
        stats.xg_per_shot,
        expected_xg_per_shot,
    )

    if shots:
        expected_goals_minus_xg = (
            goals - expected_goals if expected_goals is not None else None
        )

        evaluator.check_number(
            f"{prefix}.goals_minus_xg",
            stats.goals_minus_xg,
            expected_goals_minus_xg,
        )

    evaluator.check(
        f"{prefix}.shot_invariants",
        (0 <= stats.goals_from_shots <= stats.shots_on_target <= stats.total_shots),
        "Invalid relationship between goals and shots",
    )


def evaluate_defending(
    evaluator: AnalyticsEvaluator,
    prefix: str,
    profile: TeamMatchStats | PlayerMatchStats,
    events: list[Event],
) -> None:
    stats = profile.defending

    pressures = events_of_type(
        events,
        "Pressure",
    )

    high_pressures = []
    pressures_without_location = []

    for event in pressures:
        location = get_location(event.raw_data.get("location"))

        if location is None:
            pressures_without_location.append(event)

        elif location[0] >= 80.0:
            high_pressures.append(event)

    counterpressures = [
        event for event in pressures if event.raw_data.get("counterpress") is True
    ]

    tackles = []
    favourable_tackles = []
    unfavourable_tackles = []
    unknown_tackle_outcomes = []

    for event in events_of_type(events, "Duel"):
        duel = event.raw_data.get("duel", {})

        duel_type = duel.get("type") or {}

        if not isinstance(duel_type, dict):
            continue

        if duel_type.get("name") != "Tackle":
            continue

        tackles.append(event)

        outcome_data = duel.get("outcome")

        outcome = outcome_data.get("name") if isinstance(outcome_data, dict) else None

        if isinstance(outcome, str) and outcome in {
            "Won",
            "Success",
            "Success In Play",
            "Success Out",
        }:
            favourable_tackles.append(event)

        elif isinstance(outcome, str) and outcome in {
            "Lost In Play",
            "Lost Out",
        }:
            unfavourable_tackles.append(event)

        else:
            unknown_tackle_outcomes.append(event)

    recoveries = []
    failed_recoveries = []

    for event in events_of_type(
        events,
        "Ball Recovery",
    ):
        recovery = event.raw_data.get(
            "ball_recovery",
            {},
        )

        if recovery.get("recovery_failure") is True:
            failed_recoveries.append(event)
        else:
            recoveries.append(event)

    expected_metrics = {
        "pressures": pressures,
        "high_pressures": high_pressures,
        "counterpressures": counterpressures,
        "pressures_without_location": (pressures_without_location),
        "tackles": tackles,
        "favourable_tackles": favourable_tackles,
        "unfavourable_tackles": unfavourable_tackles,
        "unknown_tackle_outcomes": unknown_tackle_outcomes,
        "interceptions": events_of_type(
            events,
            "Interception",
        ),
        "ball_recoveries": recoveries,
        "failed_recoveries": failed_recoveries,
        "clearances": events_of_type(
            events,
            "Clearance",
        ),
        "block_events": events_of_type(
            events,
            "Block",
        ),
    }

    for metric_name, expected_events in expected_metrics.items():
        metric = getattr(
            stats,
            metric_name,
        )

        evaluator.check_equal(
            f"{prefix}.{metric_name}.count",
            metric.count,
            len(expected_events),
        )

        evaluator.check_equal(
            f"{prefix}.{metric_name}.event_ids",
            metric.event_ids,
            event_ids(expected_events),
        )

    expected_tackle_pct = (
        calculate_expected_percentage(
            len(favourable_tackles),
            len(tackles),
        )
        if not unknown_tackle_outcomes
        else None
    )

    evaluator.check_number(
        f"{prefix}.favourable_tackle_pct",
        stats.favourable_tackle_pct,
        expected_tackle_pct,
    )

    evaluator.check_equal(
        f"{prefix}.tackle_reconciliation",
        stats.tackles.count,
        (
            stats.favourable_tackles.count
            + stats.unfavourable_tackles.count
            + stats.unknown_tackle_outcomes.count
        ),
    )


def evaluate_progression(
    evaluator: AnalyticsEvaluator,
    prefix: str,
    profile: TeamMatchStats | PlayerMatchStats,
    events: list[Event],
) -> None:
    movement_groups = [
        (
            "passes",
            profile.progression.passes,
            events_of_type(events, "Pass"),
        ),
        (
            "carries",
            profile.progression.carries,
            events_of_type(events, "Carry"),
        ),
    ]

    for group_name, metrics, eligible_events in movement_groups:
        group_prefix = f"{prefix}.{group_name}"

        evaluator.check_evidence(
            group_prefix,
            metrics,
            eligible_events,
        )

        evidence_counts = [
            (
                "progressive_actions",
                metrics.progressive_actions,
                metrics.progressive_event_ids,
            ),
            (
                "final_third_entries",
                metrics.final_third_entries,
                metrics.final_third_entry_event_ids,
            ),
            (
                "penalty_area_entries",
                metrics.penalty_area_entries,
                metrics.penalty_area_entry_event_ids,
            ),
        ]

        for metric_name, count, ids in evidence_counts:
            evaluator.check_equal(
                f"{group_prefix}.{metric_name}",
                count,
                len(ids),
            )

            evaluator.check(
                f"{group_prefix}.{metric_name}.range",
                0 <= count <= len(eligible_events),
                "Movement count outside valid bounds",
            )

        evaluator.check(
            f"{group_prefix}.forward_distance",
            metrics.observed_forward_distance_units >= 0,
            "Forward distance cannot be negative",
        )


def evaluate_profile(
    evaluator: AnalyticsEvaluator,
    prefix: str,
    profile: TeamMatchStats | PlayerMatchStats,
    events: list[Event],
) -> None:
    evaluator.check_equal(
        f"{prefix}.observed_event_ids",
        profile.observed_event_ids,
        event_ids(events),
    )

    evaluator.check_equal(
        f"{prefix}.observed_event_count",
        profile.observed_event_count,
        len(events),
    )

    evaluator.check_evidence(
        f"{prefix}.shooting",
        profile.shooting,
        events_of_type(events, "Shot"),
    )

    evaluator.check_evidence(
        f"{prefix}.passing",
        profile.passing,
        events_of_type(events, "Pass"),
    )

    evaluator.check_evidence(
        f"{prefix}.defending",
        profile.defending,
        events,
    )

    evaluate_shooting(
        evaluator,
        f"{prefix}.shooting",
        profile,
        events,
    )

    evaluator.check_equal(
        f"{prefix}.passing.recalculation",
        profile.passing,
        calculate_passing_stats(events),
    )

    evaluate_progression(
        evaluator,
        f"{prefix}.progression",
        profile,
        events,
    )

    evaluate_defending(
        evaluator,
        f"{prefix}.defending",
        profile,
        events,
    )


def evaluate_team(
    evaluator: AnalyticsEvaluator,
    prefix: str,
    team: TeamMatchStats,
    events: list[Event],
    match_id: int,
) -> None:
    evaluator.check_equal(
        f"{prefix}.match_id",
        team.match_id,
        match_id,
    )

    evaluator.check(
        f"{prefix}.has_events",
        bool(events),
        "Team has no eligible events",
    )

    evaluate_profile(
        evaluator,
        prefix,
        team,
        events,
    )

    expected_player_events: dict[int, list[Event]] = {}

    for event in events:
        if event.player_id is not None:
            expected_player_events.setdefault(
                event.player_id,
                [],
            ).append(event)

    expected_player_ids = tuple(sorted(expected_player_events))

    actual_player_ids = tuple(player.player_id for player in team.players)

    evaluator.check_equal(
        f"{prefix}.player_ids",
        actual_player_ids,
        expected_player_ids,
    )

    evaluator.check_equal(
        f"{prefix}.observed_player_count",
        team.observed_player_count,
        len(expected_player_ids),
    )

    for player in team.players:
        player_prefix = f"{prefix}.player.{player.player_id}"

        evaluator.check_equal(
            f"{player_prefix}.match_id",
            player.match_id,
            match_id,
        )

        evaluator.check_equal(
            f"{player_prefix}.team_id",
            player.team_id,
            team.team_id,
        )

        player_events = expected_player_events.get(
            player.player_id,
            [],
        )

        evaluate_profile(
            evaluator,
            player_prefix,
            player,
            player_events,
        )

    attributed_event_count = sum(event.player_id is not None for event in events)

    evaluator.check_equal(
        f"{prefix}.player_event_reconciliation",
        sum(player.observed_event_count for player in team.players),
        attributed_event_count,
    )


def evaluate_match_report(
    report: MatchStats,
    events: list[Event],
    *,
    match: Match | None = None,
) -> EvaluationReport:
    evaluator = AnalyticsEvaluator()

    eligible_events = [event for event in events if event.period in MATCH_PLAY_PERIODS]

    evaluator.check(
        "match.events.unique_ids",
        (len(eligible_events) == len(set(event_ids(eligible_events)))),
        "Duplicate match event identifiers",
    )

    evaluator.check(
        "match.events.match_scope",
        all(event.match_id == report.match_id for event in eligible_events),
        "Events from another match were supplied",
    )

    evaluator.check(
        "match.teams.distinct",
        report.home.team_id != report.away.team_id,
        "Home and away teams must be different",
    )

    if match is not None:
        evaluator.check_equal(
            "match.match_id",
            report.match_id,
            match.match_id,
        )

        evaluator.check_equal(
            "match.home_team_id",
            report.home.team_id,
            match.home_team_id,
        )

        evaluator.check_equal(
            "match.away_team_id",
            report.away.team_id,
            match.away_team_id,
        )

        evaluator.check_equal(
            "match.home_score",
            report.home_score,
            match.home_score,
        )

        evaluator.check_equal(
            "match.away_score",
            report.away_score,
            match.away_score,
        )

    scoped_events = [
        event for event in eligible_events if event.match_id == report.match_id
    ]

    allowed_team_ids = {
        report.home.team_id,
        report.away.team_id,
        None,
    }

    evaluator.check(
        "match.events.team_scope",
        all(event.team_id in allowed_team_ids for event in scoped_events),
        "Unexpected team identifiers",
    )

    home_events = [
        event for event in scoped_events if event.team_id == report.home.team_id
    ]

    away_events = [
        event for event in scoped_events if event.team_id == report.away.team_id
    ]

    unassigned_events = [event for event in scoped_events if event.team_id is None]

    evaluator.check_equal(
        "match.unassigned_event_ids",
        report.unassigned_event_ids,
        event_ids(unassigned_events),
    )

    evaluator.check_equal(
        "match.observed_event_count",
        report.observed_event_count,
        len(eligible_events),
    )

    evaluator.check(
        "match.team_event_isolation",
        set(report.home.observed_event_ids).isdisjoint(report.away.observed_event_ids),
        "Home and away evidence overlaps",
    )

    evaluate_team(
        evaluator,
        "home",
        report.home,
        home_events,
        report.match_id,
    )

    evaluate_team(
        evaluator,
        "away",
        report.away,
        away_events,
        report.match_id,
    )

    return evaluator.build_report(report.match_id)


def evaluate_match(
    session: Session,
    match_id: int,
) -> EvaluationReport:
    match = get_match(
        session,
        match_id,
    )

    if match is None:
        raise ValueError(f"Match {match_id} not found")

    report = get_match_stats(
        session,
        match_id,
    )

    events = get_match_events(
        session,
        match_id,
    )

    return evaluate_match_report(
        report,
        events,
        match=match,
    )
