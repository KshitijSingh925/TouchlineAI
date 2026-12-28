from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Event


def get_match_events(
    session: Session,
    match_id: int,
    *,
    team_id: int | None = None,
    player_id: int | None = None,
    event_type: str | None = None,
    periods: Sequence[int] | None = None,
) -> list[Event]:
    statement = select(Event).where(Event.match_id == match_id)

    if team_id is not None:
        statement = statement.where(Event.team_id == team_id)

    if player_id is not None:
        statement = statement.where(Event.player_id == player_id)

    if event_type is not None:
        statement = statement.where(Event.event_type == event_type)

    if periods is not None:
        statement = statement.where(Event.period.in_(periods))

    statement = statement.order_by(Event.event_index)

    return list(session.scalars(statement).all())
