"""Rookie slot study tables for the War Room page's Draft study tab.

Reuses analyze.py's filters and definitions (12-team, 1QB, full PPR, straight 3-round rookie
drafts, 2017-2023 classes, 3-season window, absolute tiers, hit = Star or Hit). Adds the
position split: hit rate, star rate, bust rate, value and PPG for each position within each
range of slots, plus what positions go at each slot and who went there each class.

Intervals: cluster bootstrap over distinct players (thousands of leagues drafting the same
rookie are one outcome, not thousands).

Usage: python3 -I build_study_site.py PICKS_CSV OUTCOMES_CSV SEASONS_CSV RESULTS_DIR OUT_JSON [PPG_TREND_CSV]
"""
import json
import sys

import numpy as np
import pandas as pd

PICKS, OUTC, SEAS, RES, OUT = sys.argv[1:6]
TREND = sys.argv[6] if len(sys.argv) > 6 else "/home/claude/rookie/dash/ppg_trend.csv"
TEAMS, ROUNDS, B = 12, 3, 1500
TIERS = ["Star", "Hit", "Solid", "Miss", "Bust", "DNP"]  # DNP = never an 8-game season, counted as a miss
POS = ["RB", "WR", "TE", "QB"]
RANGES = [("1.01-1.03", 1, 1, 3), ("1.04-1.06", 1, 4, 6), ("1.07-1.09", 1, 7, 9), ("1.10-1.12", 1, 10, 12),
          ("2.01-2.06", 2, 1, 6), ("2.07-2.12", 2, 7, 12), ("3.01-3.06", 3, 1, 6), ("3.07-3.12", 3, 7, 12)]
rng = np.random.default_rng(2026)

p = pd.read_csv(PICKS, dtype={"player_id": str, "draft_id": str, "league_id": str})
o = pd.read_csv(OUTC, dtype={"sleeper_id": str})
s = pd.read_csv(SEAS)
p = p[(p.teams.fillna(TEAMS) == TEAMS) & p.season.between(2017, 2024) & (p["round"] <= ROUNDS)]
p = p.merge(o, left_on="player_id", right_on="sleeper_id", how="left")
p["is_rookie"] = p.rookie_class == p.season
share = p.groupby("draft_id").is_rookie.mean()
p = p[p.draft_id.isin(share[share >= 0.8].index) & p.is_rookie].copy()
p["pir"] = p.pick_no - (p["round"] - 1) * TEAMS
p = p[p.pir.between(1, TEAMS)]
p["slot"] = p["round"].astype(int).astype(str) + "." + p.pir.astype(int).map("{:02d}".format)
p["pos"] = p.position.where(p.position.isin(POS), p.pos)
p["tier"] = p.tier.replace({"No qualifying season": "DNP"})
p.loc[p.tier == "DNP", "vor_per_season"] = 0.0
p["defined"] = p.tier.isin(TIERS)
p["hitflag"] = p.tier.isin(["Star", "Hit"]).astype(float)
p["starflag"] = (p.tier == "Star").astype(float)
p["bustflag"] = (p.tier == "Bust").astype(float)
H = p[(p.rookie_class <= 2023) & (p.type == "linear")].copy()

# healthy-season PPG over career years 1-3 (total points / total games across 8+ game seasons)
q = s[s.qual][["player_id", "season", "pts", "games", "ppg"]]
cls = o.dropna(subset=["gsis_id"]).set_index("gsis_id").rookie_class
q = q[q.player_id.isin(cls.index)].copy()
q["yr"] = q.season - q.player_id.map(cls) + 1
q = q[q.yr.between(1, 3)]
ppg3 = q.groupby("player_id").apply(lambda g: g.pts.sum() / g.games.sum())
ppg_y = {k: q[q.yr == k].set_index("player_id").ppg for k in (1, 2, 3)}
H["ppgall"] = H.gsis_id.map(ppg3)  # 3-year PPG (not "ppg3": that name is year 3 below)
for k in (1, 2, 3):
    H[f"ppg{k}"] = H.gsis_id.map(ppg_y[k])

# PPG over every game played in years 1-3 (no 8-game filter); a rookie who never played counts as 0.
# Used for the median per pick, which then carries no survivor bias.
qa = s[["player_id", "season", "pts", "games"]].copy()
qa = qa[qa.player_id.isin(cls.index)]
qa["yr"] = qa.season - qa.player_id.map(cls) + 1
qa = qa[qa.yr.between(1, 3)].groupby("player_id")[["pts", "games"]].sum()
H["ppgany"] = H.gsis_id.map(qa.pts / qa.games).fillna(0.0)
players = H.player_id.unique()
idx = {pid: i for i, pid in enumerate(players)}
C = rng.multinomial(len(players), np.full(len(players), 1 / len(players)), size=B).astype(float)


def est(df, col):
    d = df[df[col].notna()]
    if d.empty:
        return None
    g = d.groupby("player_id").agg(w=(col, "size"), y=(col, "mean"))
    W = C[:, g.index.map(idx).values] * g.w.values
    with np.errstate(invalid="ignore", divide="ignore"):
        reps = (W * g.y.values).sum(1) / W.sum(1)
    lo, hi = np.nanpercentile(reps, [2.5, 97.5])
    return [round(float(np.average(g.y, weights=g.w)), 3), round(float(lo), 3), round(float(hi), 3),
            round(float(np.nanstd(reps)), 3)]


def eff(df):
    w = df.groupby("player_id").size()
    return round(float(w.sum() ** 2 / (w ** 2).sum()), 1) if len(w) else 0.0


def block(df, total):
    d = df[df.defined].copy()
    for c in ("hitflag", "starflag", "bustflag"):
        d.loc[:, c] = d[c]
    return {"picks": int(len(df)), "share": round(len(df) / total, 3) if total else None,
            "players": int(df.player_id.nunique()), "eff": eff(df),
            "noq": round(1 - len(d) / len(df), 3) if len(df) else None,
            "hit": est(d, "hitflag"), "star": est(d, "starflag"), "bust": est(d, "bustflag"),
            "vor": est(d.assign(v=d.vor_per_season), "v"),
            "ppg3": est(df, "ppgall"), "ppg": [est(df, f"ppg{k}") for k in (1, 2, 3)]}


# ---- positions within slot ranges ----
ranges = []
for lab, r, a, b in RANGES:
    R = H[(H["round"] == r) & H.pir.between(a, b)]
    row = {"range": lab, "all": block(R, len(R)), "pos": {}}
    for pos in POS:
        sub = R[R.pos == pos]
        if len(sub):
            row["pos"][pos] = block(sub, len(R))
    ranges.append(row)

# ---- each position by round (career arc) ----
by_round = []
for r in (1, 2, 3):
    R = H[H["round"] == r]
    by_round.append({"round": r, "all": block(R, len(R)),
                     "pos": {pos: block(R[R.pos == pos], len(R)) for pos in POS if (R.pos == pos).any()}})

# ---- slot table: position mix and who went there each class ----
tier_of = dict(zip(o.sleeper_id, o.tier))
slots = []
bs = pd.read_csv(f"{RES}/by_slot.csv", dtype={"slot": str}).set_index("slot")
for sl in sorted(H.slot.unique(), key=lambda x: (int(x[0]), int(x[2:]))):
    S = H[H.slot == sl]
    mix = {pos: round(float((S.pos == pos).mean()), 3) for pos in POS}
    who = []
    for c, g in S.groupby("rookie_class"):
        if len(g) < 20:
            continue
        top = g.groupby(["player_id", "name", "pos"]).size().sort_values(ascending=False)
        (pid, nm, pos), n = top.index[0], top.iloc[0]
        who.append({"cls": int(c), "n": nm, "p": pos, "share": round(n / len(g), 2), "tier": tier_of.get(pid)})
    b = bs.loc[sl]
    d = S[S.defined]
    slots.append({"slot": sl, "picks": int(len(S)), "eff": float(b.eff_players), "mix": mix, "who": who,
                  "hit": [b["hit_rate%"] / 100, b["hit_lo%"] / 100, b["hit_hi%"] / 100],
                  "tiers": {t: round(float((d.tier == t).mean()), 3) for t in TIERS},
                  "noq": float(b.no_qual_season_pct) / 100, "vor": float(b.vor_mean),
                  "ppg3": est(S[S.pos != "QB"], "ppgall"),
                  "med": round(float(S[S.pos != "QB"].ppgany.median()), 1) if (S.pos != "QB").any() else None,
                  "medAll": round(float(S.ppgany.median()), 1),
                  "ppg": [est(S[S.pos != "QB"], f"ppg{k}") for k in (1, 2, 3)]})

# PPG at each tier line, averaged over 2017-2025 (tiers are rank-based, so the PPG moves a little by year)
CUT_RANKS = {"RB": [12, 24, 36, 48], "WR": [12, 24, 36, 48], "QB": [6, 12, 18, 24], "TE": [6, 12, 18, 24]}
sq = s[s.qual & s.season.between(2017, 2025)]
cuts = {}
for pos, rks in CUT_RANKS.items():
    g = sq[sq.pos == pos]
    cuts[pos] = [round(float(g.groupby("season").ppg.apply(lambda d: d.sort_values(ascending=False).iloc[k - 1] if len(d) >= k else np.nan).mean()), 1) for k in rks]
read = lambda n: pd.read_csv(f"{RES}/{n}.csv").replace({np.nan: None}).to_dict("records")
out = {"coverage": json.load(open(f"{RES}/coverage.json")), "ranges": ranges, "byRound": by_round, "slots": slots,
       "seats": read("by_seat"), "rounds": read("by_round"), "era": read("era_split"), "snake": read("snake_by_round"),
       "c2024": read("class2024_by_round"), "y1": read("year1_signal"),
       # PPG trend table (ppg_trend.py): 3-year PPG, each year, within-player trend per year, all with SEM
       "trend": pd.read_csv(TREND).replace({np.nan: None}).to_dict("records"),
       "surplus": pd.read_csv(f"{RES}/player_surplus.csv").assign(rookie_class=lambda d: d.rookie_class.astype(int))
       [["name", "pos", "rookie_class", "tier", "median_pick", "vor", "exp_vor", "surplus"]].round(1).to_dict("records"),
       "cuts": cuts,
       "headline": {"classes": "2017-2023", "drafts": int(H.draft_id.nunique()), "leagues": int(H.league_id.nunique()),
                    "picks": int(len(H)), "players": int(H.player_id.nunique())}}
json.dump(out, open(OUT, "w"), separators=(",", ":"))

# console summary: best position by range
for rr in ranges:
    line = [rr["range"]]
    for pos in POS:
        x = rr["pos"].get(pos)
        if x and x["hit"]:
            line.append(f"{pos} {x['share']:.0%} hit {x['hit'][0]:.0%} [{x['hit'][1]:.0%}-{x['hit'][2]:.0%}] star {x['star'][0]:.0%} n={x['players']}")
    print(" | ".join(line))
print(round(len(json.dumps(out)) / 1024), "KB")
