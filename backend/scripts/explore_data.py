import json
from pathlib import Path
from urllib.request import urlopen
from collections import Counter

BASE_URL = (
    "https://raw.githubusercontent.com/"
    "hudl/open-data/master/data"
)

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"


def load_json(relative_path: str) -> list:
    local_path = RAW_DATA_DIR / relative_path

    local_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if local_path.exists():
        print(f"Using cached data: {relative_path}")

        with local_path.open(
            encoding="utf-8"
        ) as file:
            return json.load(file)

    url = f"{BASE_URL}/{relative_path}"

    print(f"Downloading: {relative_path}")

    with urlopen(url, timeout=60) as response:
        raw_data = response.read()

    data = json.loads(raw_data)

    local_path.write_bytes(raw_data)

    return data


def main():
    competitions = load_json("competitions.json")

    print(
        f"\nTotal competition-season records: "
        f"{len(competitions)}"
    )

    print("\nAvailable competitions:\n")

    for competition in competitions:
        print(
            f"{competition['competition_id']:>4} | "
            f"{competition['season_id']:>4} | "
            f"{competition['competition_name']} | "
            f"{competition['season_name']}"
        )

    world_cup = next(
        competition
        for competition in competitions
        if competition["competition_name"]
        == "FIFA World Cup"
        and competition["season_name"] == "2022"
    )

    competition_id = world_cup["competition_id"]
    season_id = world_cup["season_id"]

    print(f"Competition ID: {competition_id}")
    print(f"Season ID: {season_id}")

    matches = load_json(
        f"matches/{competition_id}/{season_id}.json"
    )

    print(f"\nTotal available matches: {len(matches)}")

    for match in matches:
        home_team = match["home_team"]["home_team_name"]
        away_team = match["away_team"]["away_team_name"]

        print(
            f"{match['match_id']} | "
            f"{home_team} vs {away_team}"
        )

        final_match = next(
        match
        for match in matches
        if {
            match["home_team"]["home_team_name"],
            match["away_team"]["away_team_name"],
        } == {"Argentina", "France"}
    )

    match_id = final_match["match_id"]

    print(f"\nSelected match ID: {match_id}")

    events = load_json(
        f"events/{match_id}.json"
    )

    lineups = load_json(
        f"lineups/{match_id}.json"
    )

    print(f"Total events: {len(events)}")
    print(f"Teams in lineups: {len(lineups)}")

    #Counting Shots,passes,pressures and shots taken by each team
    pass_count = 0
    shot_count = 0
    pressure_count = 0

    for event in events:
        if event["type"]["name"] == "Pass":
            pass_count += 1
        if event["type"]["name"] == "Shot":
            shot_count += 1
        if event["type"]["name"] == "Pressure":
            pressure_count += 1

    print(f"Total Passes: {pass_count}")
    print(f"Total Shots: {shot_count}")
    print(f"Total Pressures: {pressure_count}")

    shots_by_team = {}

    for event in events:
        if event["type"]["name"] == "Shot":
            team_name = event["team"]["name"]
            if team_name not in shots_by_team:
                shots_by_team[team_name] = 0
            shots_by_team[team_name] += 1

    print("Shots by team \n\n")
    for team, shots in shots_by_team.items():
        print(f"{team} shots: {shots}")


    event_counts = Counter(
        event["type"]["name"]
        for event in events
    )

    print("\nEvent type distribution:")

    for event_type, count in event_counts.most_common():
        print(f"{event_type:<25} {count}")

    first_shot = next(
        event
        for event in events
        if event["type"]["name"] == "Shot"
    )

    print("\nExample shot event:")

    print(json.dumps(first_shot, indent=2))
    
if __name__ == "__main__":
    main()