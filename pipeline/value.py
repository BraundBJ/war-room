"""Actual value for every projected 2026 player in Brady's league format.

Replacement levels come from the 2025 season (healthy players, 8+ games), filling 12 lineups of
1QB / 2RB / 2WR / 1TE / 3FLEX greedily by PPG; replacement = best non-starter at each position.
Held constant across horizons (the v3.5 fix: re-solving per year inflates long-horizon value).

Season value  = P(healthy season) x max(0, projected PPG - replacement) x games if healthy
Contender     = 1.0 x rest of 2026 + 0.5 x 2027 + 0.25 x 2028 + 0.1 x 2029
Rebuilder     = 0 x rest of 2026 + 0.3 x 2027 + 0.8 x 2028 + 1.0 x 2029 + 1.0 x 2030 + 0.8 x 2031
(2030-2031 come from extend_horizons.py aging curves)
Low / high    = the same with each horizon's 10th / 90th percentile PPG.

Usage: python3 -I value.py PROJECTIONS FEATURES IDMAP ROSTERS USERS OUT_CSV
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from wrconf import ROOT, SEASON, WEEK, REST, LATE_MIN, BACK_BY, LAST_WEEK, PLAYOFF  # noqa: E402
import json
import sys
import numpy as np
import pandas as pd
from scipy.stats import norm

PROJ, FEAT, IDMAP, ROSTERS, USERS, OUT = sys.argv[1:7]
TEAMS = 12
SLOTS = {"QB": 1, "RB": 2, "WR": 2, "TE": 1}
FLEX = 3
W_CONTEND = {0: 1.0, 1: 0.5, 2: 0.25, 3: 0.1, 4: 0.0, 5: 0.0}
# Rebuilder: built to contend in the next two seasons, with 2029-2031 still counting but less (Dec 7:
# the old 0/0.3/0.8/1.0/1.0/0.8 put 72% of the weight on 2029-2031).
W_REBUILD = {0: 0.1, 1: 1.0, 2: 0.9, 3: 0.6, 4: 0.35, 5: 0.2}
# Full upside, E[max(0, PPG - replacement)]: the expected value of a season above replacement. The Dec 2
# change to zero upside was picked on mean absolute error, which favors predicting low when 85% of
# outcomes are zero; on squared error and mean bias the full-upside value fits realized value best, and
# zero upside undervalued young players relative to veterans (Dec 7 recheck of valuation_oof.parquet).
UPSIDE_SHARE = 1.0
# Same total weight for both modes (in full-season units; the rest of 2026 is 10 of 17 weeks), so a
# value means points per season of that team's window and contender vs rebuilder only reflects WHEN
# a player produces, not how many seasons are being added up.
_SEASON = {0: REST / 17, 1: 1, 2: 1, 3: 1, 4: 1, 5: 1}
for _W in (W_CONTEND, W_REBUILD):
    if not REST:
        _W[0] = 0.0
    _tot = sum(_W[h] * _SEASON[h] for h in _W)
    for h in _W:
        _W[h] = _W[h] / _tot

T = pd.read_parquet(FEAT)
pool = T[(T.season == 2025) & (T.full_games >= 8)][["player_id", "pos", "full_ppg"]].sort_values("full_ppg", ascending=False)
start = set()
for pos, n in SLOTS.items():
    start |= set(pool[pool.pos == pos].head(n * TEAMS).player_id)
flex = pool[~pool.player_id.isin(start) & pool.pos.isin(["RB", "WR", "TE"])].head(FLEX * TEAMS)
start |= set(flex.player_id)
repl = {pos: float(pool[(pool.pos == pos) & ~pool.player_id.isin(start)].full_ppg.iloc[0]) for pos in SLOTS}
starters = {pos: int(pool[(pool.pos == pos) & pool.player_id.isin(start)].shape[0]) for pos in SLOTS}
print("replacement PPG", {k: round(v, 2) for k, v in repl.items()}, "starters", starters)

P = pd.read_csv(PROJ)
# Use actual available waiver-wire quality, capped at the theoretical starter threshold.
_id_map = pd.read_csv(IDMAP, low_memory=False).dropna(subset=["gsis_id", "sleeper_id"])
_map = dict(zip(_id_map.gsis_id, _id_map.sleeper_id.astype(int).astype(str)))
_rostered = {str(pid) for roster in json.load(open(ROSTERS)) for pid in (roster.get("players") or [])}
_free = P[P.player_id.map(_map).notna() & ~P.player_id.map(_map).isin(_rostered)]
for pos in SLOTS:
    candidates = (_free.loc[_free.pos == pos, "ppg1"] * (_free.loc[_free.pos == pos, "phealthy1"] / 0.85).clip(upper=1)).dropna().nlargest(2)
    if len(candidates):
        repl[pos] = max(0.0, min(repl[pos], float(candidates.mean())))
# rest-of-2026 availability from the return-timing model: a healthy rest of season needs 4+ games,
# so he must be back by week 14
import os
_io = json.load(open(os.path.join(os.path.dirname(PROJ), "injury_outlook.json")))
_ids = pd.read_csv(IDMAP, low_memory=False).dropna(subset=["sleeper_id", "gsis_id"])
_g2s = dict(zip(_ids.gsis_id, _ids.sleeper_id.astype(int).astype(str)))
def _inj(row):
    """Rest-of-season adjustment for a current injury: (healthy chance, games if healthy, PPG)."""
    st = _io["status"].get(_g2s.get(row.player_id))
    ph, g, ppg = row.phealthy0, row.games0, row.ppg0
    if not st or REST <= 0:
        return ph, g, ppg
    back = [st["back"].get(str(w), 1.0) for w in range(WEEK + 1, LAST_WEEK + 1)]
    avail = sum(back) / len(back)          # share of the remaining weeks he's expected to be available
    if st["kind"] == "q":
        # next game only: 73% he plays, and if he does he scores qmult x his usual
        g = g * avail
        ppg = ppg * (REST - 1 + (st.get("qmult") or 0.86)) / REST
        return ph, g, ppg
    by = st["back"].get(str(BACK_BY), 0.0)
    ph_new = min(ph, by)
    # given a healthy rest of season (back by BACK_BY), the games he still plays
    g_new = min(g, g * avail / max(by, 1e-6)) if by > 0 else 0.0
    return ph_new, g_new, ppg
_adj = P.apply(_inj, axis=1, result_type="expand")
# Nov 24 (Brady): the rest-of-2026 ("now") value ignores injuries unless the player is on IR or PUP.
# Everyone else gets a 100% healthy chance and his full games-if-healthy, so a Questionable tag or a
# short absence doesn't cut his value. IR/PUP players keep the return-timing adjustment above.
# Later seasons keep the model's healthy chance. Weekly projections and playoff odds are unchanged.
IR_LIKE = ("IR", "PUP")
_on_ir = P.player_id.map(lambda g: (_io["status"].get(_g2s.get(g)) or {}).get("status") in IR_LIKE)
P["phealthy0"] = np.where(_on_ir, _adj[0], 1.0)
P["games0"] = np.where(_on_ir, _adj[1], P.games0)
P["ppg0"] = np.where(_on_ir, _adj[2], P.ppg0)

# Smooth each player's healthy chance across 2027-2031 (Dec 8). The per-season models are fit separately and
# sometimes lurch for no reason (e.g. 0.70 in 2028, then 0.08 in 2029). Each season becomes a weighted average
# of itself and its neighbors (1/4, 1/2, 1/4; the end seasons 2/3 own, 1/3 neighbor). The rest of 2026 is
# left alone: it carries current injury news. Backtest (valuation_oof, 2016-2025 origins with all three
# future seasons): rank correlation for relevant players 0.516 -> 0.532 and RMSE 38.7 -> 38.2; capping
# year-to-year falls instead did worse.
_ph = np.column_stack([P[f"phealthy{h}"].clip(0, 1).values for h in range(1, 6)])
_sm = np.empty_like(_ph)
_sm[:, 0] = (2 * _ph[:, 0] + _ph[:, 1]) / 3
_sm[:, 1:4] = 0.25 * _ph[:, 0:3] + 0.5 * _ph[:, 1:4] + 0.25 * _ph[:, 2:5]
_sm[:, 4] = (2 * _ph[:, 4] + _ph[:, 3]) / 3
for h in range(1, 6):
    P[f"phealthy{h}_raw"] = P[f"phealthy{h}"]
    P[f"phealthy{h}"] = _sm[:, h - 1]
print("now value: injuries ignored except IR/PUP,", int(_on_ir.sum()), "players on IR/PUP keep the adjustment")
r = P.pos.map(repl)
Z90 = 1.2816  # normal 90th percentile
for h in range(6):
    # spread of a healthy season's PPG, from the calibrated 10th-90th percentile band
    P[f"sd{h}"] = ((P[f"ppg{h}_p90"] - P[f"ppg{h}_p10"]) / (2 * Z90)).clip(lower=0.5)
    # expected points over replacement counting upside: E[max(0, PPG - repl)] for normal PPG.
    # A bad season costs nothing beyond being benched; a breakout counts in full.
    z = (P[f"ppg{h}"] - r) / P[f"sd{h}"]
    pos_part = P[f"sd{h}"] * norm.pdf(z) + (P[f"ppg{h}"] - r) * norm.cdf(z)
    ph = P[f"phealthy{h}"].clip(0, 1)
    partial = P[f"partial_games{h}"].fillna(0) if h else 0.0
    P[f"eg{h}"] = (ph * P[f"games{h}"] + (1 - ph) * partial).clip(0, REST if h == 0 else 17)
    central = (P[f"ppg{h}"] - r).clip(lower=0)
    P[f"v{h}"] = P[f"eg{h}"] * (central + UPSIDE_SHARE * (pos_part - central))
    P[f"v{h}_mean"] = P[f"eg{h}"] * central
    for tag, col in (("_lo", f"ppg{h}_p10"), ("_hi", f"ppg{h}_p90")):
        P[f"v{h}{tag}"] = P[f"eg{h}"] * (P[col] - r).clip(lower=0)
for name, wts in (("contender", W_CONTEND), ("rebuilder", W_REBUILD)):
    for tag in ("", "_lo", "_hi", "_mean"):
        P[f"{name}{tag}"] = sum(wts[h] * P[f"v{h}{tag}"] for h in wts)

ids = pd.read_csv(IDMAP, low_memory=False).dropna(subset=["sleeper_id", "gsis_id"])
ids["sleeper_id"] = ids.sleeper_id.astype(int).astype(str)
P["sleeper_id"] = P.player_id.map(dict(zip(ids.gsis_id, ids.sleeper_id)))
users = {u["user_id"]: u.get("display_name") for u in json.load(open(USERS))}
owner = {pid: users.get(ro["owner_id"]) for ro in json.load(open(ROSTERS)) for pid in (ro.get("players") or [])}
P["owner"] = P.sleeper_id.map(owner).fillna("Free agent")
P["contender_rank"] = P.contender.rank(ascending=False, method="min").astype(int)
P["rebuilder_rank"] = P.rebuilder.rank(ascending=False, method="min").astype(int)
P.round(3).sort_values("contender", ascending=False).to_csv(OUT, index=False)
json.dump({"replacement_ppg": repl, "starters": starters, "w_contender": W_CONTEND, "w_rebuilder": W_REBUILD},
          open(OUT.replace(".csv", "_settings.json"), "w"), indent=1)

pd.set_option("display.width", 230)
cols = ["name", "pos", "age", "owner", "ppg0", "ppg1", "ppg2", "phealthy1", "contender", "contender_lo",
        "contender_hi", "rebuilder", "contender_rank", "rebuilder_rank"]
print("\nTOP 25 CONTENDER\n", P.sort_values("contender", ascending=False).head(25)[cols].round(1).to_string(index=False))
print("\nTOP 25 REBUILDER\n", P.sort_values("rebuilder", ascending=False).head(25)[cols].round(1).to_string(index=False))
print("\nBRADY\n", P[P.owner == "BraundJB"].sort_values("contender", ascending=False)[cols].round(1).to_string(index=False))
