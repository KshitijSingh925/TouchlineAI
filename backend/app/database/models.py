from datetime import date
from typing import Any

from sqlalchemy import (
    JSON,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)

from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
)


class Base(DeclarativeBase):
    pass

class CompetitionSeason(Base):
    __tablename__ = "competition_seasons"

    competition_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    season_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    competition_name: Mapped[str]
    season_name: Mapped[str]
    country_name: Mapped[str]
    competition_gender: Mapped[str]

class Team(Base):
    __tablename__ = "teams"

    team_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    team_name: Mapped[str]

class Player(Base):
    __tablename__ = "players"

    player_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    player_name: Mapped[str]

class Match(Base):
    __tablename__ = "matches"

    __table_args__ = (
        ForeignKeyConstraint(
            ["competition_id", "season_id"],
            [
                "competition_seasons.competition_id",
                "competition_seasons.season_id",
            ],
        ),
    )

    match_id: Mapped[int] = mapped_column(
        primary_key=True
    )

    competition_id: Mapped[int]
    season_id: Mapped[int]

    home_team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.team_id")
    )

    away_team_id: Mapped[int] = mapped_column(
        ForeignKey("teams.team_id")
    )

    match_date: Mapped[date]
    home_score: Mapped[int]
    away_score: Mapped[int]

    raw_data: Mapped[dict[str, Any]] = mapped_column(
        JSON
    )

class Event(Base):
    __tablename__ = "events"

    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "event_index",
            name="uq_match_event_index",
        ),
        Index(
            "ix_events_match_type",
            "match_id",
            "event_type",
        ),
    )

    event_id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
    )

    match_id: Mapped[int] = mapped_column(
        ForeignKey("matches.match_id")
    )

    team_id: Mapped[int | None] = mapped_column(
        ForeignKey("teams.team_id")
    )

    player_id: Mapped[int | None] = mapped_column(
        ForeignKey("players.player_id")
    )

    event_index: Mapped[int]
    event_type: Mapped[str]

    period: Mapped[int]
    minute: Mapped[int]
    second: Mapped[int]

    raw_data: Mapped[dict[str, Any]] = mapped_column(
        JSON
    )