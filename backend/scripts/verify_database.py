from sqlalchemy import func, select

from app.database.models import (
    CompetitionSeason,
    Event,
    Match,
    Player,
    Team,
)

from app.database.session import SessionLocal


def main():
    with SessionLocal() as session:

        models = [
            CompetitionSeason,
            Team,
            Player,
            Match,
            Event,
        ]

        print("Database record counts:\n")

        for model in models:
            count = session.scalar(
                select(func.count()).select_from(model)
            )

            print(
                f"{model.__tablename__:<25} {count}"
            )

        print("\nMatches:")

        matches = session.scalars(
            select(Match)
        ).all()

        for match in matches:
            home_team = session.get(
                Team,
                match.home_team_id,
            )

            away_team = session.get(
                Team,
                match.away_team_id,
            )

            print(
                f"{match.match_id} | "
                f"{home_team.team_name} "
                f"{match.home_score} - "
                f"{match.away_score} "
                f"{away_team.team_name}"
            )

        print("\nEvent distribution:")

        statement = (
            select(
                Event.event_type,
                func.count(Event.event_id),
            )
            .group_by(Event.event_type)
            .order_by(func.count(Event.event_id).desc())
        )

        for event_type, count in session.execute(
            statement
        ):
            print(
                f"{event_type:<25} {count}"
            )


if __name__ == "__main__":
    main()