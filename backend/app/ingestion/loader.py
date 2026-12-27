import argparse
from datetime import date
from pathlib import Path

from sqlalchemy import delete, func, insert, select

from app.database.models import (
    CompetitionSeason,
    Event,
    Match,
    Player,
    Team
)

from app.database.session import (
    SessionLocal,
    init_db
)

from app.ingestion.source import (
    RAW_DATA_DIR,
    read_json
)

def load_match_data(
    competition_id: int,
    season_id: int,
    match_id: int,
    source_dir: Path,
):
    competitions = read_json(
        "competitions.json",
        source_dir,
    )

    competition = next(
        (
            record
            for record in competitions
            if record["competition_id"] == competition_id
            and record["season_id"] == season_id
        ),
        None,
    )

    if competition is None:
        raise ValueError(
            "Competition-season combination not found"
        )

    matches = read_json(
        f"matches/{competition_id}/{season_id}.json",
        source_dir,
    )

    match = next(
        (
            record
            for record in matches
            if record["match_id"] == match_id
        ),
        None,
    )

    if match is None:
        raise ValueError(
            f"Match {match_id} not found"
        )

    events = read_json(
        f"events/{match_id}.json",
        source_dir,
    )

    lineups = read_json(
        f"lineups/{match_id}.json",
        source_dir,
    )

    if not events:
        raise ValueError(
            f"No events found for match {match_id}"
        )

    return competition, match, events, lineups

def transform_event(
    event: dict,
    match_id: int,
) -> dict:
    team = event.get("team") or {}
    player = event.get("player") or {}

    return {
        "event_id": event["id"],
        "match_id": match_id,
        "team_id": team.get("id"),
        "player_id": player.get("id"),
        "event_index": event["index"],
        "event_type": event["type"]["name"],
        "period": event["period"],
        "minute": event["minute"],
        "second": event["second"],
        "raw_data": event,
    }

def extract_players(
    lineups: list[dict],
    events: list[dict],
) -> dict[int, str]:
    players = {}

    for team_lineup in lineups:
        for player in team_lineup["lineup"]:
            players[player["player_id"]] = (
                player["player_name"]
            )

    for event in events:
        player = event.get("player")

        if player:
            players.setdefault(
                player["id"],
                player["name"],
            )

    return players

def ingest_match(
    competition_id: int,
    season_id: int,
    match_id: int,
    source_dir: Path = RAW_DATA_DIR,
    session_factory=SessionLocal,
) -> int:
    competition, match, events, lineups = (
        load_match_data(
            competition_id,
            season_id,
            match_id,
            source_dir,
        )
    )

    players = extract_players(lineups, events)

    event_rows = [
        transform_event(event, match_id)
        for event in events
    ]

    home_team = match["home_team"]
    away_team = match["away_team"]

    valid_team_ids = {
        home_team["home_team_id"],
        away_team["away_team_id"],
    }

    for row in event_rows:
        if (
            row["team_id"] is not None
            and row["team_id"] not in valid_team_ids
        ):
            raise ValueError(
                f"Unexpected team in event {row['event_id']}"
            )

    with session_factory.begin() as session:

        # 1. Competition and season
        session.merge(
            CompetitionSeason(
                competition_id=competition_id,
                season_id=season_id,
                competition_name=competition[
                    "competition_name"
                ],
                season_name=competition["season_name"],
                country_name=competition["country_name"],
                competition_gender=competition[
                    "competition_gender"
                ],
            )
        )

        # 2. Home and away teams
        session.merge(
            Team(
                team_id=home_team["home_team_id"],
                team_name=home_team["home_team_name"],
            )
        )

        session.merge(
            Team(
                team_id=away_team["away_team_id"],
                team_name=away_team["away_team_name"],
            )
        )

        # 3. Players
        for player_id, player_name in players.items():
            session.merge(
                Player(
                    player_id=player_id,
                    player_name=player_name,
                )
            )

        session.flush()

        # 4. Match
        session.merge(
            Match(
                match_id=match_id,
                competition_id=competition_id,
                season_id=season_id,
                home_team_id=home_team["home_team_id"],
                away_team_id=away_team["away_team_id"],
                match_date=date.fromisoformat(
                    match["match_date"]
                ),
                home_score=match["home_score"],
                away_score=match["away_score"],
                raw_data=match,
            )
        )

        session.flush()

        # 5. Replace the selected match's event snapshot
        session.execute(
            delete(Event).where(
                Event.match_id == match_id
            )
        )

        # 6. Bulk insert event records
        session.execute(
            insert(Event),
            event_rows,
        )

        # 7. Validate ingestion
        loaded_events = session.scalar(
            select(func.count())
            .select_from(Event)
            .where(Event.match_id == match_id)
        )

        if loaded_events != len(events):
            raise ValueError(
                "Source and database event counts do not match"
            )

    return len(events)
def get_team_event_counts(session, match_id):
    results = (
        session.query(
            Team.team_name,
            Event.event_type,
            func.count(Event.event_id).label("event_count")
        )
        .join(
            Team,
            Event.team_id == Team.team_id
        )
        .filter(
            Event.match_id == match_id
        )
        .group_by(
            Team.team_name,
            Event.event_type
        )
        .order_by(
            Team.team_name,
            Event.event_type
        )
        .all()
    )

    team_counts = {}

    for team_name, event_type, event_count in results:
        if team_name not in team_counts:
            team_counts[team_name] = {}

        team_counts[team_name][event_type] = event_count

    print("\nEXERCISE RESULTS\n")

    for team_name, events in team_counts.items():
        print(team_name)

        for event_type, event_count in events.items():
            print(f"    {event_type}: {event_count}")

        print()

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest a StatsBomb football match"
    )

    parser.add_argument(
        "--competition-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--season-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--match-id",
        type=int,
        required=True,
    )

    args = parser.parse_args()

    init_db()

    count = ingest_match(
        competition_id=args.competition_id,
        season_id=args.season_id,
        match_id=args.match_id,
    )

    print(
        f"Successfully ingested match {args.match_id}"
    )

    print(f"Events loaded: {count}")

    with SessionLocal() as session:
        get_team_event_counts(
            session=session,
            match_id=args.match_id
        )

if __name__ == "__main__":
    main()

