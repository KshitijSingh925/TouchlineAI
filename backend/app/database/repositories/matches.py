from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import CompetitionSeason, Match


def list_competition_seasons(
    session: Session,
) -> list[CompetitionSeason]:
    statement = select(CompetitionSeason).order_by(
        CompetitionSeason.competition_name,
        CompetitionSeason.season_name,
    )

    return list(session.scalars(statement).all())


def get_match(
    session: Session,
    match_id: int,
) -> Match | None:
    return session.get(Match, match_id)


def list_matches(
    session: Session,
    competition_id: int,
    season_id: int,
) -> list[Match]:
    statement = (
        select(Match)
        .where(
            Match.competition_id == competition_id,
            Match.season_id == season_id,
        )
        .order_by(
            Match.match_date,
            Match.match_id,
        )
    )

    return list(session.scalars(statement).all())
