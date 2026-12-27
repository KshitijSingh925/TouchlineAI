import json
from pathlib import Path

import pytest

from sqlalchemy import create_engine, event, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database.models import (
    Base,
    CompetitionSeason,
    Event,
    Match,
    Player,
    Team,
)

from app.ingestion.loader import ingest_match

@pytest.fixture
def session_factory():
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(
        dbapi_connection,
        connection_record,
    ):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)

    factory = sessionmaker(bind=engine)

    try:
        yield factory
    finally:
        engine.dispose()

# Mock test data
COMPETITION_ID = 100
SEASON_ID = 200
MATCH_ID = 7001


def write_json(path: Path, records: list) -> None:
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(records),
        encoding="utf-8",
    )
# Mock Fixture data
@pytest.fixture
def source_dir(tmp_path):
    competitions = [
        {
            "competition_id": COMPETITION_ID,
            "season_id": SEASON_ID,
            "competition_name": "Test Cup",
            "season_name": "2026",
            "country_name": "Test Country",
            "competition_gender": "male",
        }
    ]

    matches = [
        {
            "match_id": MATCH_ID,
            "match_date": "2026-01-01",
            "home_team": {
                "home_team_id": 10,
                "home_team_name": "Team A",
            },
            "away_team": {
                "away_team_id": 20,
                "away_team_name": "Team B",
            },
            "home_score": 1,
            "away_score": 0,
        }
    ]

    lineups = [
        {
            "team_id": 10,
            "team_name": "Team A",
            "lineup": [
                {
                    "player_id": 101,
                    "player_name": "Player A",
                }
            ],
        },
        {
            "team_id": 20,
            "team_name": "Team B",
            "lineup": [
                {
                    "player_id": 201,
                    "player_name": "Player B",
                }
            ],
        },
    ]

    events = [
        {
            "id": "00000000-0000-0000-0000-000000000001",
            "index": 1,
            "period": 1,
            "minute": 0,
            "second": 0,
            "type": {"name": "Half Start"},
            "team": {"id": 10, "name": "Team A"},
        },
        {
            "id": "00000000-0000-0000-0000-000000000002",
            "index": 2,
            "period": 1,
            "minute": 12,
            "second": 10,
            "type": {"name": "Pass"},
            "team": {"id": 10, "name": "Team A"},
            "player": {"id": 101, "name": "Player A"},
            "location": [40, 30],
            "pass": {
                "end_location": [70, 35],
            },
        },
        {
            "id": "00000000-0000-0000-0000-000000000003",
            "index": 3,
            "period": 1,
            "minute": 12,
            "second": 15,
            "type": {"name": "Shot"},
            "team": {"id": 10, "name": "Team A"},
            "player": {"id": 101, "name": "Player A"},
            "location": [105, 40],
            "shot": {
                "statsbomb_xg": 0.25,
                "outcome": {"name": "Goal"},
            },
        },
    ]

    write_json(
        tmp_path / "competitions.json",
        competitions,
    )

    write_json(
        tmp_path
        / f"matches/{COMPETITION_ID}/{SEASON_ID}.json",
        matches,
    )

    write_json(
        tmp_path / f"events/{MATCH_ID}.json",
        events,
    )

    write_json(
        tmp_path / f"lineups/{MATCH_ID}.json",
        lineups,
    )

    return tmp_path

# TEST 1: Successful Match Ingestion

def test_ingest_match_success(
    source_dir,
    session_factory,
):
    result = ingest_match(
        competition_id=COMPETITION_ID,
        season_id=SEASON_ID,
        match_id=MATCH_ID,
        source_dir=source_dir,
        session_factory=session_factory,
    )

    assert result == 3

    with session_factory() as session:
        match = session.get(Match, MATCH_ID)

        assert match is not None
        assert match.home_score == 1
        assert match.away_score == 0

        expected_counts = {
            CompetitionSeason: 1,
            Team: 2,
            Player: 2,
            Match: 1,
            Event: 3,
        }

        for model, expected in expected_counts.items():
            actual = session.scalar(
                select(func.count())
                .select_from(model)
            )

            assert actual == expected

# TEST 2: Preserving the original raw event data

def test_ingestion_preserves_raw_event_data(
    source_dir,
    session_factory,
):
    ingest_match(
        COMPETITION_ID,
        SEASON_ID,
        MATCH_ID,
        source_dir,
        session_factory,
    )

    with session_factory() as session:
        shot = session.scalar(
            select(Event).where(
                Event.match_id == MATCH_ID,
                Event.event_type == "Shot",
            )
        )

        assert shot is not None
        assert shot.player_id == 101
        assert shot.team_id == 10

        assert shot.raw_data["location"] == [105, 40]

        assert (
            shot.raw_data["shot"]["statsbomb_xg"]
            == pytest.approx(0.25)
        )

        assert (
            shot.raw_data["shot"]["outcome"]["name"]
            == "Goal"
        )

# TEST 3: Handling events missing players
def test_ingestion_handles_missing_player(
    source_dir,
    session_factory,
):
    ingest_match(
        COMPETITION_ID,
        SEASON_ID,
        MATCH_ID,
        source_dir,
        session_factory,
    )

    with session_factory() as session:
        event = session.scalar(
            select(Event).where(
                Event.event_type == "Half Start"
            )
        )

        assert event is not None
        assert event.player_id is None

# TEST 4: Verigying Idempotency

def test_ingestion_is_idempotent(
    source_dir,
    session_factory,
):
    for _ in range(3):
        result = ingest_match(
            COMPETITION_ID,
            SEASON_ID,
            MATCH_ID,
            source_dir,
            session_factory,
        )

        assert result == 3

    with session_factory() as session:
        expected_counts = {
            CompetitionSeason: 1,
            Team: 2,
            Player: 2,
            Match: 1,
            Event: 3,
        }

        for model, expected in expected_counts.items():
            count = session.scalar(
                select(func.count())
                .select_from(model)
            )

            assert count == expected

        event_ids = session.scalars(
            select(Event.event_id)
        ).all()

        source_events = json.loads(
            (
                source_dir / f"events/{MATCH_ID}.json"
            ).read_text(encoding="utf-8")
        )

        expected_ids = {
            event["id"]
            for event in source_events
        }

        assert set(event_ids) == expected_ids

# TEST 5: Verifying how ingestion handles transactional rollback

def test_ingestion_rolls_back_on_failure(
    source_dir,
    session_factory,
):
    ingest_match(
        COMPETITION_ID,
        SEASON_ID,
        MATCH_ID,
        source_dir,
        session_factory,
    )

    match_path = (
        source_dir
        / f"matches/{COMPETITION_ID}/{SEASON_ID}.json"
    )

    matches = json.loads(
        match_path.read_text(encoding="utf-8")
    )

    matches[0]["home_score"] = 5

    write_json(match_path, matches)

    events_path = (
        source_dir / f"events/{MATCH_ID}.json"
    )

    events = json.loads(
        events_path.read_text(encoding="utf-8")
    )

    duplicate_event = events[0].copy()

    duplicate_event["id"] = (
        "00000000-0000-0000-0000-000000000004"
    )

    events.append(duplicate_event)

    write_json(events_path, events)

    with pytest.raises(IntegrityError):
        ingest_match(
            COMPETITION_ID,
            SEASON_ID,
            MATCH_ID,
            source_dir,
            session_factory,
        )

    with session_factory() as session:
        match = session.get(Match, MATCH_ID)

        assert match.home_score == 1

        event_count = session.scalar(
            select(func.count())
            .select_from(Event)
            .where(Event.match_id == MATCH_ID)
        )

        assert event_count == 3

        assert session.get(
            Event,
            duplicate_event["id"],
        ) is None

        original_shot = session.get(
            Event,
            "00000000-0000-0000-0000-000000000003",
        )

        assert original_shot is not None

# TEST 6: Rejecting Invalid Team references

def test_ingestion_rejects_invalid_team(
    source_dir,
    session_factory,
):
    events_path = (
        source_dir / f"events/{MATCH_ID}.json"
    )

    events = json.loads(
        events_path.read_text(encoding="utf-8")
    )

    events[0]["team"] = {
        "id": 999,
        "name": "Invalid Team",
    }

    write_json(events_path, events)

    with pytest.raises(
        ValueError,
        match="Unexpected team",
    ):
        ingest_match(
            COMPETITION_ID,
            SEASON_ID,
            MATCH_ID,
            source_dir,
            session_factory,
        )

    with session_factory() as session:
        match_count = session.scalar(
            select(func.count()).select_from(Match)
        )

        event_count = session.scalar(
            select(func.count()).select_from(Event)
        )

        assert match_count == 0
        assert event_count == 0

# TEST 7: Handle missing source file

def test_ingestion_handles_missing_source_file(
    source_dir,
    session_factory,
):
    
    events_path = (
        source_dir / f"events/{MATCH_ID}.json"
    )

    events_path.unlink()

    # Act and Assert: ingestion should raise FileNotFoundError
    with pytest.raises(FileNotFoundError):
        ingest_match(
            COMPETITION_ID,
            SEASON_ID,
            MATCH_ID,
            source_dir,
            session_factory,
        )

    # Assert: no match or event records were inserted
    with session_factory() as session:
        match_count = session.scalar(
            select(func.count()).select_from(Match)
        )

        event_count = session.scalar(
            select(func.count()).select_from(Event)
        )

        assert match_count == 0
        assert event_count == 0
