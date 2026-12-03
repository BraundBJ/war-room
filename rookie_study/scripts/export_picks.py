#!/usr/bin/env python3
"""Export rounds 1-3 picks from qualifying leagues to a compact CSV.

Usage: python3 export_picks.py sleeper_rookie.db rookie_picks.csv
"""
import csv
import sqlite3
import sys

db_path, out_path = sys.argv[1], sys.argv[2]
db = sqlite3.connect(db_path)
rows = db.execute("""
    SELECT d.draft_id, d.league_id, d.season, d.type, d.rounds, d.teams, d.player_type,
           p.pick_no, p.round, p.draft_slot, p.player_id, p.position, p.years_exp, p.picked_by
    FROM picks p
    JOIN drafts d USING(draft_id)
    JOIN leagues l USING(league_id)
    WHERE l.qualifies = 1 AND d.status = 'complete' AND p.round <= 3
    ORDER BY d.draft_id, p.pick_no""")
cols = ["draft_id", "league_id", "season", "type", "rounds", "teams", "player_type",
        "pick_no", "round", "draft_slot", "player_id", "position", "years_exp", "picked_by"]
n = 0
with open(out_path, "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(cols)
    for r in rows:
        w.writerow(r)
        n += 1
print(f"Wrote {n:,} picks to {out_path}")
