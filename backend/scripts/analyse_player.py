import argparse
from dataclasses import asdict
from pprint import pprint

from sqlalchemy.orm import Session

from app.analytics.common import MATCH_PLAY_PERIODS
from app.analytics.player import get_player_match_stats
from app.database.repositories.entities import (
    get_player,
    get_team,
)
from app.database.repositories.events import get_match_events
from app.database.repositories.matches import get_match
from app.database.session import SessionLocal


def remove_event_evidence(data: dict) -> dict:
    summary = {}

    for key, value in data.items():
        if key == "event_ids" or key.endswith("_event_ids"):
            continue

        if isinstance(value, dict):
            summary[key] = remove_event_evidence(value)

        else:
            summary[key] = value

    return summary


def print_observed_players(
    session: Session,
    match_id: int,
    team_ids: tuple[int, ...],
) -> None:
    events = get_match_events(
        session,
        match_id,
        periods=MATCH_PLAY_PERIODS,
    )

    observed_players: dict[int, set[int]] = {}

    for event in events:
        if event.team_id is None or event.player_id is None:
            continue

        observed_players.setdefault(
            event.team_id,
            set(),
        ).add(event.player_id)

    for team_id in team_ids:
        team = get_team(
            session,
            team_id,
        )

        team_name = team.team_name if team is not None else f"Team {team_id}"

        print()
        print("=" * 60)
        print(f"{team_name} | Team ID: {team_id}")
        print("=" * 60)

        player_ids = observed_players.get(
            team_id,
            set(),
        )

        for player_id in sorted(player_ids):
            player = get_player(
                session,
                player_id,
            )

            player_name = player.player_name if player is not None else "Unknown player"

            print(f"{player_id}: {player_name}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Discover players with recorded match events "
            "or inspect individual player statistics."
        )
    )

    parser.add_argument(
        "--match-id",
        type=int,
        required=True,
    )

    parser.add_argument(
        "--team-id",
        type=int,
    )

    parser.add_argument(
        "--player-id",
        type=int,
    )

    args = parser.parse_args()

    if (args.team_id is None) != (args.player_id is None):
        parser.error("--team-id and --player-id must be supplied together")

    with SessionLocal() as session:
        match = get_match(
            session,
            args.match_id,
        )

        if match is None:
            parser.error(f"Match {args.match_id} not found")

        if args.player_id is None:
            print_observed_players(
                session,
                match.match_id,
                (
                    match.home_team_id,
                    match.away_team_id,
                ),
            )

            return

        try:
            stats = get_player_match_stats(
                session,
                match_id=args.match_id,
                team_id=args.team_id,
                player_id=args.player_id,
            )
        except ValueError as error:
            parser.error(str(error))

        player = get_player(
            session,
            args.player_id,
        )

        team = get_team(
            session,
            args.team_id,
        )

        player_name = (
            player.player_name if player is not None else f"Player {args.player_id}"
        )

        team_name = team.team_name if team is not None else f"Team {args.team_id}"

        print()
        print("=" * 60)
        print(player_name.upper())
        print(f"Team: {team_name}")
        print(f"Match ID: {stats.match_id}")
        print(f"Player ID: {stats.player_id}")

        print(f"Observed match events: {stats.observed_event_count}")

        print("=" * 60)

        sections = [
            ("SHOOTING", stats.shooting),
            ("PASSING", stats.passing),
            ("PROGRESSION", stats.progression),
            ("DEFENDING", stats.defending),
        ]

        for title, metric in sections:
            print()
            print(title)
            print("-" * 60)

            summary = remove_event_evidence(asdict(metric))

            pprint(
                summary,
                sort_dicts=False,
                width=80,
            )


if __name__ == "__main__":
    main()
