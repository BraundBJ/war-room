#!/usr/bin/env bash
# Weekly War Room build: download data, rerun the model, write site/index.html.
# Usage: WR_ROOT=/path/to/work ./run.sh      (WR_WEEK=N to force a week; SKIP_DOWNLOAD=1 to reuse data)
#        MODE=light ./run.sh   reuse the last weekly model (work/stats from cache); refresh only Sleeper data
#                              (injuries, rosters, schedule), market values, and everything valued from them
set -euo pipefail
REPO="$(cd "$(dirname "$0")" && pwd)"
export WR_ROOT="${WR_ROOT:-$REPO/work}"
L=1313707182407024640
S="$WR_ROOT/stats"; R="$WR_ROOT/league/raw"; IDS="$WR_ROOT/rookie/raw/db_playerids.csv"
mkdir -p "$S/raw" "$S/proj" "$S/results" "$R" "$WR_ROOT/rookie/raw" "$WR_ROOT/rookie/results" "$WR_ROOT/war-room" "$WR_ROOT/site"
cp "$REPO"/pipeline/*.py "$S/"
cp "$REPO/data/slot_curves.json" "$WR_ROOT/war-room/"
cp "$REPO/data/rookie_by_slot.csv" "$WR_ROOT/rookie/results/by_slot.csv"
cp "$REPO/data/site_study.json" "$WR_ROOT/rookie/results/"

get() { [ -s "$2" ] && [ "${3:-}" != fresh ] && return 0; curl -sSfL --retry 3 -o "$2.tmp" "$1" && mv "$2.tmp" "$2" || { rm -f "$2.tmp"; echo "skip $1"; }; }
# Optional evidence for the expanded board only. Never serve a stale contract file on failure.
rm -f "$S/raw/expanded_contracts.parquet"
get https://github.com/nflverse/nflverse-data/releases/download/contracts/historical_contracts.parquet "$S/raw/expanded_contracts.parquet" fresh
MODE="${MODE:-full}"
# A forced week cannot safely reuse another week's features.
if [ -n "${WR_WEEK:-}" ]; then MODE=full; fi
if [ "$MODE" = light ] && { [ ! -s "$S/proj/projections_2026.csv" ] || [ ! -s "$S/features.parquet" ] || [ ! -s "$S/week.json" ] || ! head -n 1 "$S/proj/projections_2026.csv" | grep -q 'partial_games5.*aging_level_ppg'; }; then
  echo "no cached weekly model: running the full build"; MODE=full
fi
if [ "$MODE" = light ]; then
  cd "$R"; A=https://api.sleeper.app/v1
  for p in league/$L league/$L/users league/$L/rosters league/$L/traded_picks league/$L/drafts state/nfl; do
    curl -sSf -A war-room -o "$(echo $p | tr / _).json" "$A/$p"; done
  curl -sSf -A war-room -o players_nfl.json "$A/players/nfl"
  for w in $(seq 0 18); do curl -sSf -A war-room -o "tx_$w.json" "$A/league/$L/transactions/$w"; done
  for w in $(seq 1 17); do curl -sSf -A war-room -o "matchups_$w.json" "$A/league/$L/matchups/$w"; done
  curl -sSfL --retry 3 -o "$S/raw/fantasycalc.json" "https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=1&numTeams=12&ppr=1" || echo "market values unavailable"
  cd "$S"
  curl -sSfL --retry 3 -o "$S/raw/games.csv.tmp" https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv && mv "$S/raw/games.csv.tmp" "$S/raw/games.csv" || echo "schedule unavailable"
  # A light refresh can cross the championship before the next full build.
  python3 season_clock.py close-if-final
  rm -f proj/week_proj.json proj/playoff_proj.json
  python3 injury_returns.py raw features.parquet "$R/players_nfl.json" "$IDS" proj/injury_outlook.json
  [ -s proj/week_model.pkl ] && python3 week_proj.py predict proj raw/games.csv "$R/players_nfl.json" "$IDS" || echo "no weekly model yet"
  python3 value.py proj/projections_2026.csv features.parquet "$IDS" "$R/league_${L}_rosters.json" "$R/league_${L}_users.json" proj/actual_values.csv
  python3 playoff_proj.py proj raw/games.csv "$R/players_nfl.json" || echo "playoff projections skipped"
  python3 team_value.py proj/actual_values.csv proj/actual_values_settings.json "$R/league_${L}_rosters.json" "$R/league_${L}_users.json" proj
  python3 picks_value.py proj/picks.json
  python3 build_site_data.py "$WR_ROOT/site/data.json"
  python3 "$REPO/assemble.py" "$WR_ROOT" "$REPO"
  exit 0
fi

if [ "${SKIP_DOWNLOAD:-0}" != 1 ]; then
  B=https://github.com/nflverse/nflverse-data/releases/download
  cd "$S/raw"
  for y in $(seq 1999 2026); do f=""; [ "$y" = 2026 ] && f=fresh
    get "$B/stats_player/stats_player_week_$y.csv" "week_$y.csv" $f; done
  for y in $(seq 2012 2026); do f=""; [ "$y" = 2026 ] && f=fresh
    [ "$y" -ge 2013 ] && get "$B/snap_counts/snap_counts_$y.csv" "snaps_$y.csv" $f
    get "$B/pbp/play_by_play_$y.parquet" "pbp_$y.parquet" $f
    get "$B/injuries/injuries_$y.csv" "injuries_$y.csv" $f
    get "$B/depth_charts/depth_charts_$y.csv" "depth_$y.csv" $f
  done
  get "$B/players/players.csv" players.csv fresh
  get https://github.com/nflverse/nflverse-data/releases/download/schedules/games.csv games.csv fresh
  get https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv "$IDS" fresh
  cd "$R"; A=https://api.sleeper.app/v1
  for p in league/$L league/$L/users league/$L/rosters league/$L/traded_picks league/$L/drafts state/nfl; do
    curl -sSf -A war-room -o "$(echo $p | tr / _).json" "$A/$p"; done
  curl -sSf -A war-room -o players_nfl.json "$A/players/nfl"
  for w in $(seq 0 18); do curl -sSf -A war-room -o "tx_$w.json" "$A/league/$L/transactions/$w"; done
  for w in $(seq 1 17); do curl -sSf -A war-room -o "matchups_$w.json" "$A/league/$L/matchups/$w"; done
  curl -sSfL --retry 3 -o "$S/raw/fantasycalc.json" "https://api.fantasycalc.com/values/current?isDynasty=true&numQbs=1&numTeams=12&ppr=1" || echo "market values unavailable"
fi

# last completed regular-season week of 2026
cd "$S"
python3 - <<'PY'
import json, os, pandas as pd
S = os.environ["WR_ROOT"] + "/stats"
from season_clock import completed_week
w = int(os.environ.get("WR_WEEK") or completed_week(f"{S}/raw/week_2026.csv", f"{S}/raw/games.csv"))
if not 4 <= w <= 18:
    raise ValueError(f"Unsupported 2026 week: {w}")
json.dump({"week": w}, open(f"{S}/week.json", "w")); print("week", w)
PY

python3 build_features.py raw features.parquet
python3 weekly_data.py raw raw/games.csv weekly_rows.parquet
python3 week_proj.py train weekly_rows.parquet proj
python3 score_2026.py features.parquet "$IDS" "$R/league_${L}_rosters.json" "$R/league_${L}_users.json" results/scores_2026.csv
python3 injury_returns.py raw features.parquet "$R/players_nfl.json" "$IDS" proj/injury_outlook.json
python3 week_proj.py predict proj raw/games.csv "$R/players_nfl.json" "$IDS"
python3 project.py features.parquet raw/players.csv proj
python3 valuation_validation.py proj/valuation_oof.parquet proj
python3 rookie_validation.py features.parquet raw/players.csv proj
python3 extend_horizons.py features.parquet raw/players.csv proj/projections_2026.csv
python3 -W ignore age_cliffs.py raw proj/projections_2026.csv
python3 value.py proj/projections_2026.csv features.parquet "$IDS" "$R/league_${L}_rosters.json" "$R/league_${L}_users.json" proj/actual_values.csv
python3 playoff_proj.py proj raw/games.csv "$R/players_nfl.json" || echo "playoff projections skipped"
python3 team_value.py proj/actual_values.csv proj/actual_values_settings.json "$R/league_${L}_rosters.json" "$R/league_${L}_users.json" proj
python3 picks_value.py proj/picks.json
python3 build_site_data.py "$WR_ROOT/site/data.json"
python3 "$REPO/assemble.py" "$WR_ROOT" "$REPO"
