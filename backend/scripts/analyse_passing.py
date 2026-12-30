import argparse
from dataclasses import asdict

from app.analytics.passing import (
    get_team_passing_stats,
)

from app.analytics.common import validate_team_match

from app.database.repositories.entities import get_team
from app.database.repositories.matches import get_match

from app.database.session import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Analyse match passing performance"
    )

    parser.add_argument(
        "--match-id",
        type=int,
        required=True,
    )

    args = parser.parse_args()

    with SessionLocal() as session:

        match = get_match(session, args.match_id)

        if match is None:
            raise ValueError(
                f"Match {args.match_id} not found"
            )

        for team_id in (
            match.home_team_id,
            match.away_team_id,
        ):
            team = get_team(session, team_id)

            stats = get_team_passing_stats(
                session,
                match_id=args.match_id,
                team_id=team_id,
            )

            print(f"\n{team.team_name}")
            print("-" * 40)

            for metric, value in asdict(stats).items():

                if metric.endswith("_event_ids"):
                    continue

                if value is None:
                    value = "N/A"

                elif isinstance(value, float):
                    value = f"{value:.2f}"

                label = metric.replace("_", " ").title()

                print(f"{label:<32} {value}")

            print(
                f"Supporting pass events: "
                f"{len(stats.pass_event_ids)}"
            )

            print(
                f"Chance creation evidence: "
                f"{len(stats.chance_creating_event_ids)}"
            )


if __name__ == "__main__":
    main()