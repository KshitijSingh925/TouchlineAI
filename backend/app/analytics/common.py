from sqlalchemy.orm import Session

from app.database.models import Match
from app.database.repositories.matches import get_match


MATCH_PLAY_PERIODS = (1, 2, 3, 4)


def calculate_percentage(
    numerator: int,
    denominator: int,
) -> float | None:
    if denominator == 0:
        return None

    return (numerator / denominator) * 100


def validate_team_match(
    session: Session,
    match_id: int,
    team_id: int,
) -> Match:

    match = get_match(session, match_id)

    if match is None:
        raise ValueError(
            f"Match {match_id} not found"
        )

    if team_id not in {
        match.home_team_id,
        match.away_team_id,
    }:
        raise ValueError(
            f"Team {team_id} did not participate "
            f"in match {match_id}"
        )

    return match