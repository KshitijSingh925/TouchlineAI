import argparse

from app.analytics.defending import (
    DefensiveStats,
    get_team_defensive_stats,
)
from app.database.repositories.entities import get_team
from app.database.repositories.matches import get_match
from app.database.session import SessionLocal


def format_percentage(
    value: float | None,
) -> str:
    if value is None:
        return "N/A"

    return f"{value:.2f}%"


def print_defensive_stats(
    team_name: str,
    stats: DefensiveStats,
) -> None:
    print()
    print("=" * 52)
    print(team_name.upper())
    print("=" * 52)

    print("\nPRESSING")

    print(f"Total pressures: {stats.pressures.count}")

    print(f"High pressures: {stats.high_pressures.count}")

    print(f"Counterpressures: {stats.counterpressures.count}")

    print(f"Pressures without location: {stats.pressures_without_location.count}")

    print("\nTACKLING")

    print(f"Total recorded tackles: {stats.tackles.count}")

    print(f"Favourable tackles: {stats.favourable_tackles.count}")

    print(f"Unfavourable tackles: {stats.unfavourable_tackles.count}")

    print(f"Unknown tackle outcomes: {stats.unknown_tackle_outcomes.count}")

    print(
        "Favourable tackle percentage: "
        f"{format_percentage(stats.favourable_tackle_pct)}"
    )

    print("\nOTHER DEFENSIVE EVENTS")

    print(f"Interceptions: {stats.interceptions.count}")

    print(f"Ball recoveries: {stats.ball_recoveries.count}")

    print(f"Failed recoveries: {stats.failed_recoveries.count}")

    print(f"Clearances: {stats.clearances.count}")

    print(f"Block events: {stats.block_events.count}")

    print("\nEVIDENCE SUMMARY")

    print(f"Supporting pressure events: {len(stats.pressures.event_ids)}")

    print(f"Supporting tackle events: {len(stats.tackles.event_ids)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=("Inspect defensive statistics for both teams in a match.")
    )

    parser.add_argument(
        "--match-id",
        type=int,
        required=True,
        help="StatsBomb match identifier",
    )

    args = parser.parse_args()

    with SessionLocal() as session:
        match = get_match(
            session,
            args.match_id,
        )

        if match is None:
            parser.error(f"Match {args.match_id} not found")

        print(f"\nDefensive analysis for match {match.match_id}")

        team_ids = (
            match.home_team_id,
            match.away_team_id,
        )

        for team_id in team_ids:
            team = get_team(
                session,
                team_id,
            )

            team_name = team.team_name if team is not None else f"Team {team_id}"

            stats = get_team_defensive_stats(
                session,
                match_id=match.match_id,
                team_id=team_id,
            )

            print_defensive_stats(
                team_name,
                stats,
            )


if __name__ == "__main__":
    main()
