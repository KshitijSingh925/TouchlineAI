from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Event, Player, Team


def get_team(
    session: Session,
    team_id: int,
) -> Team | None:
    return session.get(Team, team_id)


def get_player(
    session: Session,
    player_id: int,
) -> Player | None:
    return session.get(Player, player_id)


def get_event_players(
    session: Session,
    match_id: int,
    team_id: int | None = None,
) -> list[Player]:
    statement = (
        select(Player)
        .join(
            Event,
            Event.player_id == Player.player_id,
        )
        .where(Event.match_id == match_id)
    )

    if team_id is not None:
        statement = statement.where(Event.team_id == team_id)

    statement = statement.distinct().order_by(
        Player.player_name,
        Player.player_id,
    )

    return list(session.scalars(statement).all())
