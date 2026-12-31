import argparse
from dataclasses import asdict

from app.analytics.progression import (
    get_team_progression_stats,
)

from app.database.repositories.entities import get_team
from app.database.repositories.matches import get_match
from app.database.session import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyse football ball progression")

    parser.add_argument(
        "--match-id",
        type=int,
        required=True,
    )

    args = parser.parse_args()

    with SessionLocal() as session:
        match = get_match(
            session,
            args.match_id,
        )

        if match is None:
            raise ValueError(f"Match {args.match_id} not found")

        for team_id in (
            match.home_team_id,
            match.away_team_id,
        ):
            team = get_team(session, team_id)

            stats = get_team_progression_stats(
                session,
                args.match_id,
                team_id,
            )

            print(f"\n{team.team_name}")
            print("=" * 45)

            for name, movement in (
                ("Passing Progression", stats.passes),
                ("Carrying Progression", stats.carries),
            ):
                print(f"\n{name}")
                print("-" * 45)

                for metric, value in asdict(movement).items():
                    if metric.endswith("_event_ids"):
                        continue

                    if isinstance(value, float):
                        value = f"{value:.2f}"

                    label = metric.replace("_", " ").title()

                    print(f"{label:<38} {value}")

            print(f"\nIncomplete passes: {stats.incomplete_passes}")

            print(f"Unknown pass outcomes: {stats.unknown_pass_outcomes}")


if __name__ == "__main__":
    main()
