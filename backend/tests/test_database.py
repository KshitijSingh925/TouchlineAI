from sqlalchemy import create_engine, inspect

from app.database.models import Base


def test_database_creates_expected_tables():
    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(bind=engine)

    tables = set(
        inspect(engine).get_table_names()
    )

    expected_tables = {
        "competition_seasons",
        "teams",
        "players",
        "matches",
        "events",
    }

    assert tables == expected_tables

    engine.dispose()