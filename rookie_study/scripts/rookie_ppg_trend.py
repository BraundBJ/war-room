"""PPG trend per rookie draft slot, years 1-3, with player-clustered SEM. RB/WR/TE only.

For each slot (straight drafts, 2019-2023 classes, rookie drafts only):
  * y1..y3: mean PPG in that career year over picks whose player had a healthy (8+ game) season.
  * ppg3: total points / total games across healthy seasons in years 1-3.
  * slope: within-player OLS slope of PPG on career year, players with >= 2 healthy seasons,
    averaged over the slot's picks. Measures development, free of the survivor effect.
  * *_sem: standard error = SD of the cluster bootstrap over players (2000 draws).

Usage: python3 -I ppg_trend.py PICKS_CSV OUTCOMES_CSV SEASONS_CSV OUT_CSV
"""
import sys
import numpy as np
import pandas as pd

PICKS, OUTC, SEAS, OUT = sys.argv[1:5]
TEAMS, B = 12, 2000
rng = np.random.default_rng(31)

p = pd.read_csv(PICKS, dtype={"player_id": str, "draft_id": str})
o = pd.read_csv(OUTC, dtype={"sleeper_id": str})
s = pd.read_csv(SEAS)
p = p[(p.teams.fillna(TEAMS) == TEAMS) & p.season.between(2017, 2024) & (p["round"] <= 3)]
p = p.merge(o[["sleeper_id", "gsis_id", "pos", "rookie_class"]],
            left_on="player_id", right_on="sleeper_id", how="left")
p["is_rookie"] = p.rookie_class == p.season
share = p.groupby("draft_id").is_rookie.mean()
p = p[p.draft_id.isin(share[share >= 0.8].index) & p.is_rookie]
p = p[(p.type == "linear") & (p.rookie_class <= 2023)].copy()
p["pir"] = p.pick_no - (p["round"] - 1) * TEAMS
p = p[p.pir.between(1, TEAMS)]
p["slot"] = p["round"].astype(int).astype(str) + "." + p.pir.astype(int).map("{:02d}".format)
p["pos"] = p.position.where(p.position.isin(["QB", "RB", "WR", "TE"]), p.pos)
p = p[p.pos.isin(["RB", "WR", "TE"])]

# player-level outcomes
q = s[s.qual][["player_id", "season", "ppg", "pts", "games"]].rename(columns={"player_id": "gsis_id"})
q = q.merge(o[["gsis_id", "rookie_class"]].drop_duplicates("gsis_id"), on="gsis_id")
q["year"] = q.season - q.rookie_class + 1
q = q[q.year.between(1, 3)]
pl = {}
for gid, g in q.groupby("gsis_id"):
    rec = {f"y{int(r.year)}": r.ppg for r in g.itertuples()}
    rec["ppg3"] = g.pts.sum() / g.games.sum()
    if len(g) >= 2:
        rec["slope"] = float(np.polyfit(g.year, g.ppg, 1)[0])
    pl[gid] = rec
P = pd.DataFrame.from_dict(pl, orient="index")
p = p.join(P, on="gsis_id")

players = p.player_id.unique()
idx = {pid: i for i, pid in enumerate(players)}
C = rng.multinomial(len(players), np.full(len(players), 1 / len(players)), size=B).astype(float)


def est(df, col):
    d = df[df[col].notna()]
    if d.empty:
        return np.nan, np.nan, 0
    g = d.groupby("player_id").agg(w=(col, "size"), y=(col, "first"))
    W = C[:, g.index.map(idx).values] * g.w.values
    with np.errstate(invalid="ignore", divide="ignore"):
        reps = (W * g.y.values).sum(1) / W.sum(1)
    return float(np.average(g.y, weights=g.w)), float(np.nanstd(reps, ddof=1)), len(g)


order = sorted(p.slot.unique(), key=lambda x: (int(x.split(".")[0]), int(x.split(".")[1])))
rows = []
for i, sl in enumerate(order, 1):
    sub = p[p.slot == sl]
    rec = {"slot": sl, "pick": i}
    for col in ["ppg3", "y1", "y2", "y3", "slope"]:
        m, se, n = est(sub, col)
        rec[col], rec[f"{col}_sem"] = round(m, 2), round(se, 2)
        if col in ("ppg3", "slope"):
            rec[f"{col}_players"] = n
    rows.append(rec)
out = pd.DataFrame(rows)
out.to_csv(OUT, index=False)
pd.set_option("display.width", 200)
print(out.to_string(index=False))
