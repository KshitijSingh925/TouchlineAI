import argparse
from collections import Counter

from app.database.repositories.entities import (
    get_event_players,
    get_team,
)

from app.database.repositories.events import (
    get_match_events,
)

from app.database.repositories.matches import (
    get_match,
)

from app.database.session import SessionLocal


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--match-id",
        type=int,
        required=True,
    )

    args = parser.parse_args()

    with SessionLocal() as session:
        match = get_match(
            session,
            args.match_id,
        )

        if match is None:
            print("Match not found")
            return

        home_team = get_team(
            session,
            match.home_team_id,
        )

        away_team = get_team(
            session,
            match.away_team_id,
        )

        print(
            f"{home_team.team_name} "
            f"{match.home_score} - "
            f"{match.away_score} "
            f"{away_team.team_name}"
        )

        print(f"Match ID: {match.match_id}")

        print("\nRecorded event players:")

        players = get_event_players(
            session,
            args.match_id,
        )

        for player in players:
            print(f"{player.player_id} | {player.player_name}")

        print("\nEvent type distribution:")

        events = get_match_events(
            session,
            args.match_id,
        )

        counts = Counter(event.event_type for event in events)

        for event_type, count in counts.most_common():
            print(f"{event_type}: {count}")

        shots = get_match_events(
            session,
            args.match_id,
            event_type="Shot",
            periods=[1, 2, 3, 4],
        )

        print(f"\nShots excluding penalty shootout: {len(shots)}")


if __name__ == "__main__":
    main()
