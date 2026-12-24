"""Use completed regular-season games only. Sleeper post_season can mean fantasy playoffs."""
import json
from pathlib import Path
import sys

import pandas as pd


def schedule(path):
    games = pd.read_csv(path)
    return games[(games.season == 2026) & (games.game_type == "REG")]


def completed_week(stats_path, games_path):
    games = schedule(games_path)
    stats = pd.read_csv(stats_path, usecols=["game_id", "season_type", "week"])
    ids = set(stats.loc[stats.season_type == "REG", "game_id"])
    done = 0
    for week, frame in games.groupby("week", sort=True):
        if week != done + 1 or not set(frame.game_id).issubset(ids):
            break
        done = int(week)
    return done


def close_if_final():
    # Never advance cached training data during a light run. Suppress live
    # fantasy projections once *all* Week 17 games have a final score.
    from wrconf import LAST_WEEK, REST, MODEL_WEEK
    path = Path("raw/games.csv")
    if REST and path.exists():
        games = schedule(path)
        final = games[games.week == LAST_WEEK]
        if len(final) == 16 and final[["home_score", "away_score"]].notna().all().all():
            Path("week.json").write_text(json.dumps({"week": LAST_WEEK, "modelWeek": MODEL_WEEK}))


if __name__ == "__main__" and sys.argv[1:] == ["close-if-final"]:
    close_if_final()
