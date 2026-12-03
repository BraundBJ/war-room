"""Rookie draft slot analysis: 12-team dynasty, 1QB, full PPR, no TE premium, rounds 1-3.

Usage: python3 -I analyze.py PICKS_CSV OUTCOMES_CSV SEASONS_CSV OUT_DIR

Method
  * Unit = pick. Each slot's rate is what a manager holding that slot experienced.
  * Inference = cluster bootstrap over players: thousands of leagues drafting the same
    rookie class are not independent, so intervals resample distinct players.
  * Tiers are absolute (same bar at every slot), from build_outcomes.py.
  * Hit rate = Star + Hit (a starter-level season). Picks whose player never logged a
    qualifying (8+ game) season count as DNP, a miss (no survivor bias).
  * Headline = 2017-2023 classes on a 3-year window. 2024 class shown separately (2 years).
  * Year-1 signal predicts years 2-3 only, so year 1 never grades itself.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

PICKS, OUTC, SEAS, OUT = sys.argv[1:5]
os.makedirs(OUT, exist_ok=True)
TIERS = ["Star", "Hit", "Solid", "Miss", "Bust", "DNP"]  # DNP = never played an 8-game season (counts as a miss)
TEAMS, ROUNDS, B = 12, 3, 2000
rng = np.random.default_rng(2026)

# ---------- load and filter ----------
p = pd.read_csv(PICKS, dtype={"player_id": str, "draft_id": str, "league_id": str})
o = pd.read_csv(OUTC, dtype={"sleeper_id": str})
s = pd.read_csv(SEAS)
cov = {"picks_in_file": len(p), "drafts_in_file": p.draft_id.nunique()}

p = p[(p.teams.fillna(TEAMS) == TEAMS) & p.season.between(2017, 2024) & (p["round"] <= ROUNDS)]
p = p.merge(o, left_on="player_id", right_on="sleeper_id", how="left")
p["is_rookie"] = p.rookie_class == p.season
share = p.groupby("draft_id").is_rookie.mean()
rookie_drafts = share[share >= 0.8].index
cov["drafts_dropped_not_rookie_draft"] = int((share < 0.8).sum())
p = p[p.draft_id.isin(rookie_drafts)]
cov["picks_dropped_non_rookie_player"] = int((~p.is_rookie).sum())
p = p[p.is_rookie].copy()
p["pir"] = p.pick_no - (p["round"] - 1) * TEAMS
p = p[p.pir.between(1, TEAMS)]
p["slot"] = p["round"].astype(int).astype(str) + "." + p.pir.astype(int).map("{:02d}".format)
p["pos"] = p.position.where(p.position.isin(["QB", "RB", "WR", "TE"]), p.pos)  # position at draft time
p["tier"] = p.tier.replace({"No qualifying season": "DNP"})
p.loc[p.tier == "DNP", "vor_per_season"] = 0.0   # no qualifying season: no value
p["defined"] = p.tier.isin(TIERS)
p["hitflag"] = p.tier.isin(["Star", "Hit"]).astype(float)

cov.update(rookie_drafts_used=int(p.draft_id.nunique()), leagues=int(p.league_id.nunique()),
           picks_used=len(p), linear_drafts=int(p[p.type == "linear"].draft_id.nunique()),
           snake_drafts=int(p[p.type == "snake"].draft_id.nunique()),
           distinct_players=int(p.player_id.nunique()))


# ---------- cluster bootstrap machinery ----------
class Boot:
    """Resample distinct players once; reuse the same draws for every table so
    intervals on slots, rounds and seat sums are mutually consistent."""

    def __init__(self, df):
        self.players = df.player_id.unique()
        self.idx = {pid: i for i, pid in enumerate(self.players)}
        k = len(self.players)
        self.C = rng.multinomial(k, np.full(k, 1 / k), size=B).astype(float)  # B x k

    def est(self, df, col):
        d = df[df.defined]
        if d.empty:
            return np.nan, np.nan, np.nan, np.full(B, np.nan)
        g = d.groupby("player_id").agg(w=(col, "size"), y=(col, "mean"))
        cols = g.index.map(self.idx).values
        W = self.C[:, cols] * g.w.values
        with np.errstate(invalid="ignore", divide="ignore"):
            reps = (W * g.y.values).sum(1) / W.sum(1)
        point = float(np.average(g.y, weights=g.w))
        lo, hi = np.nanpercentile(reps, [2.5, 97.5])
        return point, float(lo), float(hi), reps


def summarize(df, boot, label):
    d = df[df.defined]
    n, nd = len(df), len(d)
    w = d.groupby("player_id").size()
    row = {label[0]: label[1], "picks": n, "players": int(df.player_id.nunique()),
           "eff_players": round(float(w.sum() ** 2 / (w ** 2).sum()), 1) if len(w) else 0,
           "no_qual_season_pct": round(100 * (1 - nd / n), 1) if n else np.nan}
    for t in TIERS:
        row[f"{t}%"] = round(100 * (d.tier == t).mean(), 1) if nd else np.nan
    hp, hl, hh, _ = boot.est(df, "hitflag")
    vp, vl, vh, _ = boot.est(df, "vor_per_season")
    row.update({"hit_rate%": round(100 * hp, 1), "hit_lo%": round(100 * hl, 1),
                "hit_hi%": round(100 * hh, 1), "vor_mean": round(vp, 1),
                "vor_lo": round(vl, 1), "vor_hi": round(vh, 1),
                "vor_median": round(float(d.vor_per_season.median()), 1) if nd else np.nan})
    return row


def pava_decreasing(y, w):
    """Weighted isotonic regression, non-increasing."""
    y, w = list(-np.asarray(y, float)), list(np.asarray(w, float))
    blocks = [[y[i], w[i], 1] for i in range(len(y))]
    i = 0
    while i < len(blocks) - 1:
        if blocks[i][0] > blocks[i + 1][0]:
            a, b = blocks[i], blocks[i + 1]
            tw = a[1] + b[1]
            blocks[i] = [(a[0] * a[1] + b[0] * b[1]) / tw, tw, a[2] + b[2]]
            del blocks[i + 1]
            i = max(i - 1, 0)
        else:
            i += 1
    out = []
    for v, _, c in blocks:
        out += [-v] * c
    return np.array(out)


def write(df, name):
    df.to_csv(f"{OUT}/{name}.csv", index=False)
    return df


# ---------- headline: 2017-2023, straight drafts ----------
H = p[(p.rookie_class <= 2023) & (p.type == "linear")]
bootH = Boot(H)
slot_order = sorted(H.slot.unique(), key=lambda x: (int(x.split(".")[0]), int(x.split(".")[1])))
by_slot = write(pd.DataFrame([summarize(H[H.slot == sl], bootH, ("slot", sl)) for sl in slot_order]),
                "by_slot")
by_round = write(pd.DataFrame([summarize(H[H["round"] == r], bootH, ("round", f"R{r}"))
                               for r in range(1, ROUNDS + 1)]), "by_round")

rows = []
for r in range(1, ROUNDS + 1):
    hr = H[H["round"] == r]
    for pos in ["RB", "WR", "QB", "TE"]:
        sub = hr[hr.pos == pos]
        if len(sub):
            row = summarize(sub, bootH, ("round", f"R{r}"))
            row = {"position": pos, "selected%": round(100 * len(sub) / len(hr), 1), **row}
            rows.append(row)
by_round_pos = write(pd.DataFrame(rows), "by_round_position")

# value curve across all 36 picks (isotonic smoothing, weighted by effective players)
curve = by_slot[["slot", "picks", "eff_players", "hit_rate%", "vor_mean"]].copy()
curve["pick"] = range(1, len(curve) + 1)
curve["vor_smooth"] = pava_decreasing(curve.vor_mean.fillna(0), curve.eff_players.clip(lower=1)).round(1)
curve["hit_smooth%"] = pava_decreasing(curve["hit_rate%"].fillna(0), curve.eff_players.clip(lower=1)).round(1)
base = curve.vor_smooth.iloc[0] or 1
curve["value_vs_1.01%"] = (100 * curve.vor_smooth / base).round(0)
write(curve, "value_curve")

# seats: straight draft gives seat k picks k, 12+k, 24+k
seat_rows = []
for k in range(1, TEAMS + 1):
    trio = [f"{r}.{k:02d}" for r in range(1, ROUNDS + 1)]
    sub = H[H.slot.isin(trio)]
    hits = np.zeros(B)
    vors = np.zeros(B)
    hp_sum = vp_sum = 0.0
    for sl in trio:
        hp, _, _, hr_ = bootH.est(H[H.slot == sl], "hitflag")
        vp, _, _, vr_ = bootH.est(H[H.slot == sl], "vor_per_season")
        hp_sum += hp; vp_sum += vp
        hits += np.nan_to_num(hr_, nan=hp); vors += np.nan_to_num(vr_, nan=vp)
    seat_rows.append({"seat": k, "picks": "/".join(trio), "exp_hits": round(hp_sum, 2),
                      "hits_lo": round(float(np.percentile(hits, 2.5)), 2),
                      "hits_hi": round(float(np.percentile(hits, 97.5)), 2),
                      "exp_vor": round(vp_sum, 1),
                      "vor_lo": round(float(np.percentile(vors, 2.5)), 1),
                      "vor_hi": round(float(np.percentile(vors, 97.5)), 1)})
write(pd.DataFrame(seat_rows), "by_seat")

# who actually goes at each slot (top 3 per class)
who = (H.groupby(["slot", "rookie_class", "name"]).size().rename("n").reset_index()
         .sort_values(["slot", "rookie_class", "n"], ascending=[True, True, False]))
who["share%"] = (100 * who.n / who.groupby(["slot", "rookie_class"]).n.transform("sum")).round(1)
write(who.groupby(["slot", "rookie_class"]).head(3), "who_goes_where")

# surplus: player value vs the smoothed value of the slots where he was taken
sm = dict(zip(curve.slot, curve.vor_smooth))
Hd = H[H.defined].assign(exp=lambda d: d.slot.map(sm))
sur = (Hd.groupby(["player_id", "name", "pos", "rookie_class", "tier"])
         .agg(picks=("slot", "size"), median_pick=("pick_no", "median"),
              vor=("vor_per_season", "first"), exp_vor=("exp", "mean"))
         .reset_index())
sur["surplus"] = (sur.vor - sur.exp_vor).round(1)
sur = sur[sur.picks >= 0.02 * H.draft_id.nunique()]  # drafted in >= 2% of leagues
write(sur.sort_values("surplus", ascending=False), "player_surplus")

# ---------- robustness: early market (2017-2019) vs recent (2020-2023) ----------
era_rows = []
for era, (a_, b_) in {"2017-2019 (mostly 2019)": (2017, 2019), "2020-2023": (2020, 2023)}.items():
    E = H[H.rookie_class.between(a_, b_)]
    if len(E):
        bootE = Boot(E)
        for r in range(1, ROUNDS + 1):
            era_rows.append({"era": era, **summarize(E[E["round"] == r], bootE, ("round", f"R{r}"))})
        for lo, hi in [(1, 4), (5, 8), (9, 12)]:
            sub = E[(E["round"] == 1) & E.pir.between(lo, hi)]
            era_rows.append({"era": era, **summarize(sub, bootE, ("round", f"1.{lo:02d}-1.{hi:02d}"))})
if era_rows:
    write(pd.DataFrame(era_rows), "era_split")

# ---------- robustness: snake drafts, same classes ----------
S = p[(p.rookie_class <= 2023) & (p.type == "snake")]
if len(S):
    bootS = Boot(S)
    write(pd.DataFrame([summarize(S[S["round"] == r], bootS, ("round", f"R{r}"))
                        for r in range(1, ROUNDS + 1)]), "snake_by_round")

# ---------- 2024 class, 2-year window ----------
R = p[(p.rookie_class == 2024) & (p.type == "linear")]
if len(R):
    bootR = Boot(R)
    write(pd.DataFrame([summarize(R[R["round"] == r], bootR, ("round", f"R{r}"))
                        for r in range(1, ROUNDS + 1)]), "class2024_by_round")

# ---------- year-1 PPG -> years 2-3 starter season ----------
med = p[p.rookie_class <= 2023].groupby("player_id").pick_no.median()
pl = o[o.sleeper_id.isin(med[med <= TEAMS * ROUNDS].index) & o.yr1_qual].copy()
s_q = s[s.qual & s.tier.notna()]
def later_tier(r):
    t = s_q[(s_q.player_id == r.gsis_id) & s_q.season.between(r.rookie_class + 1, r.rookie_class + 2)]
    if t.empty:
        return np.nan
    return float(t.tier.isin(["Star", "Hit"]).any())
pl["later_hit"] = [later_tier(r) for r in pl.itertuples()]
pl = pl[pl.later_hit.notna()]
bins = [0, 8, 11, 14, 17, 99]
labels = ["<8", "8-11", "11-14", "14-17", "17+"]
pl["yr1_bin"] = pd.cut(pl.yr1_ppg, bins, labels=labels, right=False)
y1 = (pl.groupby(["pos", "yr1_bin"], observed=True)
        .agg(players=("later_hit", "size"), later_hit_pct=("later_hit", "mean")).reset_index())
y1["later_hit_pct"] = (100 * y1.later_hit_pct).round(0)
write(y1, "year1_signal")

json.dump(cov, open(f"{OUT}/coverage.json", "w"), indent=1)
pd.set_option("display.width", 200)
print(json.dumps(cov, indent=1))
print(by_round.to_string(index=False))
print(by_slot[["slot", "picks", "eff_players", "Star%", "Hit%", "Bust%", "no_qual_season_pct",
               "hit_rate%", "hit_lo%", "hit_hi%", "vor_mean"]].to_string(index=False))
