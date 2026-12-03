"""Build per-player rookie outcome table from nflverse weekly stats.

Rules (agreed with Brady):
  * Sleeper-default full PPR, no TE premium.
  * Injury-neutral: a season counts only with >= MIN_GAMES regular-season games.
  * Positional finish = PPG rank among qualifying players at that position that season.
  * Tier = best qualifying season inside the window.
  * Window: classes 2017-2023 use 3 seasons (headline); 2024 uses 2 (shown separately).
  * VOR per qualifying season = max(0, PPG - replacement PPG) * 17, averaged over qualifying seasons.

Usage: python3 -I build_outcomes.py RAW_DIR OUT_CSV
"""
import sys
import pandas as pd
import numpy as np

RAW, OUT = sys.argv[1], sys.argv[2]
SEASONS = range(2017, 2026)
LAST_SEASON = 2025
MIN_GAMES = 8
POS = ["QB", "RB", "WR", "TE"]
# Tier cutoffs on positional PPG rank: (star, hit, solid, miss); beyond miss = bust
TIER_CUTS = {"RB": (12, 24, 36, 48), "WR": (12, 24, 36, 48),
             "QB": (6, 12, 18, 24), "TE": (6, 12, 18, 24)}
TIERS = ["Star", "Hit", "Solid", "Miss", "Bust"]
# Replacement = first non-starter in a 12-team 1QB/2RB/2WR/1TE/2FLEX lineup
REPL_RANK = {"QB": 13, "RB": 37, "WR": 49, "TE": 13}
WINDOW = {2017: 3, 2018: 3, 2019: 3, 2020: 3, 2021: 3, 2022: 3, 2023: 3, 2024: 2}


def sleeper_ppr(df):
    g = lambda c: df[c].fillna(0) if c in df else 0
    return (0.04 * g("passing_yards") + 4 * g("passing_tds") - 1 * g("passing_interceptions")
            + 2 * g("passing_2pt_conversions")
            + 0.1 * g("rushing_yards") + 6 * g("rushing_tds") + 2 * g("rushing_2pt_conversions")
            + 1 * g("receptions") + 0.1 * g("receiving_yards") + 6 * g("receiving_tds")
            + 2 * g("receiving_2pt_conversions")
            + 6 * g("special_teams_tds")
            - 2 * (g("rushing_fumbles_lost") + g("receiving_fumbles_lost") + g("sack_fumbles_lost")))


def tier_of(pos, rank):
    for name, cut in zip(TIERS, TIER_CUTS[pos]):
        if rank <= cut:
            return name
    return "Bust"


frames = []
for y in SEASONS:
    w = pd.read_csv(f"{RAW}/week_{y}.csv", low_memory=False)
    w = w[(w.season_type == "REG") & (w.position.isin(POS))].copy()
    w["pts"] = sleeper_ppr(w)
    frames.append(w[["player_id", "player_display_name", "position", "season", "week", "pts"]])
wk = pd.concat(frames)

season = (wk.groupby(["player_id", "season"])
            .agg(name=("player_display_name", "last"), pos=("position", "last"),
                 games=("week", "nunique"), pts=("pts", "sum"))
            .reset_index())
season["ppg"] = season.pts / season.games
season["qual"] = season.games >= MIN_GAMES

q = season[season.qual].copy()
q["pos_rank"] = q.groupby(["season", "pos"]).ppg.rank(ascending=False, method="first").astype(int)
repl = (q[q.pos_rank == q.pos.map(REPL_RANK)]
          .set_index(["season", "pos"]).ppg.rename("repl_ppg"))
q = q.join(repl, on=["season", "pos"])
q["vor"] = (q.ppg - q.repl_ppg).clip(lower=0) * 17
q["tier"] = [tier_of(p, r) for p, r in zip(q.pos, q.pos_rank)]
season = season.merge(q[["player_id", "season", "pos_rank", "vor", "tier"]],
                      on=["player_id", "season"], how="left")

# ID map: Sleeper id -> gsis id + rookie class
ids = pd.read_csv(f"{RAW}/db_playerids.csv", low_memory=False)
ids = ids.dropna(subset=["sleeper_id", "gsis_id", "draft_year"])
ids["sleeper_id"] = ids.sleeper_id.astype(int).astype(str)
ids["draft_year"] = ids.draft_year.astype(int)
ids = ids[ids.position.isin(POS) & ids.draft_year.between(2017, LAST_SEASON)]
ids = ids.drop_duplicates("sleeper_id")[["sleeper_id", "gsis_id", "name", "position",
                                         "draft_year", "draft_round", "draft_ovr"]]

rank_order = {t: i for i, t in enumerate(TIERS)}
rows = []
for r in ids.itertuples():
    s = season[season.player_id == r.gsis_id]
    win = WINDOW.get(r.draft_year)
    yr1 = s[s.season == r.draft_year]
    rec = dict(sleeper_id=r.sleeper_id, gsis_id=r.gsis_id, name=r.name, pos=r.position,
               rookie_class=r.draft_year, nfl_round=r.draft_round, nfl_pick=r.draft_ovr,
               window_years=win or 0,
               yr1_games=int(yr1.games.iloc[0]) if len(yr1) else 0,
               yr1_ppg=float(yr1.ppg.iloc[0]) if len(yr1) else np.nan,
               yr1_qual=bool(yr1.qual.iloc[0]) if len(yr1) else False)
    if win:
        sw = s[(s.season >= r.draft_year) & (s.season < r.draft_year + win) & s.qual]
        rec["qual_seasons"] = len(sw)
        if len(sw):
            best = sw.loc[sw.tier.map(rank_order).idxmin()]
            rec.update(tier=best.tier, best_rank=int(sw.pos_rank.min()),
                       best_season=int(best.season), best_ppg=float(sw.ppg.max()),
                       vor_per_season=float(sw.vor.mean()), vor_total=float(sw.vor.sum()),
                       starter_seasons=int((sw.tier.isin(["Star", "Hit"])).sum()))
        else:
            rec["tier"] = "No qualifying season"
    rows.append(rec)

out = pd.DataFrame(rows)
out.to_csv(OUT, index=False)
season.to_csv(OUT.replace(".csv", "_seasons.csv"), index=False)
print(out.groupby(["rookie_class", "tier"]).size().unstack(fill_value=0))
print(repl.unstack().round(2))
