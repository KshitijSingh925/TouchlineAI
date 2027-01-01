import argparse
from dataclasses import asdict
from pprint import pprint

from sqlalchemy.orm import Session

from app.analytics.match import (
    TeamMatchStats,
    get_match_stats,
)
from app.database.repositories.entities import (
    get_player,
    get_team,
)
from app.database.session import SessionLocal


def metric_summary(data: dict) -> dict:
    result = {}

    for key, value in data.items():
        if key == "event_ids" or key.endswith("_event_ids"):
            continue

        if isinstance(value, dict):
            result[key] = metric_summary(value)
        else:
            result[key] = value

    return result


def format_number(
    value: float | None,
) -> str:
    if value is None:
        return "N/A"

    return f"{value:.2f}"


def resolve_team_name(
    session: Session,
    team_id: int,
) -> str:
    team = get_team(
        session,
        team_id,
    )

    if team is None:
        return f"Team {team_id}"

    return team.team_name


def print_team_stats(
    session: Session,
    team_name: str,
    stats: TeamMatchStats,
    *,
    show_players: bool = False,
) -> None:
    print()
    print("=" * 65)
    print(team_name.upper())
    print("=" * 65)

    print(f"Team ID: {stats.team_id}")

    print(f"Observed match events: {stats.observed_event_count}")

    print(f"Observed players: {stats.observed_player_count}")

    sections = [
        ("SHOOTING", stats.shooting),
        ("PASSING", stats.passing),
        ("PROGRESSION", stats.progression),
        ("DEFENDING", stats.defending),
    ]

    for title, metric in sections:
        print()
        print(title)
        print("-" * 65)

        pprint(
            metric_summary(asdict(metric)),
            sort_dicts=False,
            width=80,
        )

    if not show_players:
        return

    print()
    print("INDIVIDUAL PLAYER SUMMARY")
    print("-" * 65)

    for profile in stats.players:
        player = get_player(
            session,
            profile.player_id,
        )

        player_name = (
            player.player_name if player is not None else f"Player {profile.player_id}"
        )

        print()
        print(f"{player_name} ({profile.player_id})")

        print(f"  Observed events: {profile.observed_event_count}")

        print(f"  Shots: {profile.shooting.total_shots}")

        print(f"  xG: {format_number(profile.shooting.expected_goals)}")

        print(f"  Progressive passes: {profile.progression.passes.progressive_actions}")

        print(f"  Pressures: {profile.defending.pressures.count}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=("Generate a unified football match analytics report.")
    )

    parser.add_argument(
        "--match-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--players",
        action="store_true",
        help=("Include individual player summaries"),
    )

    args = parser.parse_args()

    with SessionLocal() as session:
        try:
            result = get_match_stats(
                session,
                args.match_id,
            )

        except ValueError as error:
            parser.error(str(error))

        home_name = resolve_team_name(
            session,
            result.home.team_id,
        )

        away_name = resolve_team_name(
            session,
            result.away.team_id,
        )

        home_score = result.home_score if result.home_score is not None else "N/A"

        away_score = result.away_score if result.away_score is not None else "N/A"

        print()
        print("=" * 65)
        print("TOUCHLINE AI — MATCH ANALYTICS")
        print("=" * 65)

        print(f"Match ID: {result.match_id}")

        print(f"Recorded score: {home_name} {home_score} - {away_score} {away_name}")

        print(f"Total observed match events: {result.observed_event_count}")

        print(f"Unassigned events: {result.unassigned_event_count}")

        print_team_stats(
            session,
            home_name,
            result.home,
            show_players=args.players,
        )

        print_team_stats(
            session,
            away_name,
            result.away,
            show_players=args.players,
        )


if __name__ == "__main__":
    main()
