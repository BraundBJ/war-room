"""In-season projections from a week-7 vantage point (2026 has weeks 1-7).

For each player-season t, features = weeks 1-7 of t, full seasons t-1 and t-2, age,
experience and draft capital. Targets per horizon h:
  h=0  rest of season t (weeks 8+), PPG if 4+ games
  h=1..3  season t+h, PPG if 8+ games (a healthy season)
Two models per position x horizon (gradient boosting, NaN-native):
  PPG given a healthy season, and the probability of a healthy season.
Walk-forward CV uses completed historical labels; residuals are binned by prediction level.
Recency weight: 6-season half-life, the v3.5 finding.

Usage: python3 -I project.py FEATURES PLAYERS_CSV OUT_DIR
"""
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.dirname(_os.path.abspath(__file__)))
from wrconf import ROOT, SEASON, WEEK, MODEL_WEEK, REST, LATE_MIN, BACK_BY, LAST_WEEK, PLAYOFF  # noqa: E402
import os
import sys
import warnings
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import roc_auc_score
from scipy.stats import norm

warnings.filterwarnings("ignore")
FEAT, PLAYERS, OUT = sys.argv[1:4]
os.makedirs(OUT, exist_ok=True)
CUR, LAST_FULL = 2026, 2025
POS = ["QB", "RB", "WR", "TE"]

T = pd.read_parquet(FEAT)
pl = pd.read_csv(PLAYERS, usecols=["gsis_id", "display_name", "position", "birth_date",
                                   "rookie_season", "draft_pick", "draft_year"])
pl = pl.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id").set_index("gsis_id")

E_COLS = ["ppg", "games", "tgt_share", "car_share", "snap_pct", "opp_pg", "wopr", "td_pg", "yds_pg",
          "rz_car_pg", "rz_tgt_pg", "att_pg", "pass_epa_per_db", "car_pg", "qb_rush_yds_pg", "pass_adot",
          "wks_since_last", "comp_absent", "comp_absent_long", "depth_rank"]
P_COLS = ["ppg", "games", "tgt_share", "car_share", "snap_pct", "opp_pg", "att_pg", "qb_rush_yds_pg"]

full = T.set_index(["player_id", "season"])
# base rows: present in season t, or healthy (4+ games) in t-1 and t <= CUR
present = T.loc[T.early_games.fillna(0) > 0, ["player_id", "season"]]
carried = T[T.full_games >= 4][["player_id", "season"]].assign(season=lambda d: d.season + 1)
# plus every drafted player in his rookie and second seasons, stats or not, so injured or inactive
# young players (e.g. a high pick who hasn't played) are trained on and projected from draft capital
dr = pl[pl.draft_year.notna() & pl.position.isin(POS)].reset_index()[["gsis_id", "draft_year"]]
young = pd.concat([dr.assign(season=dr.draft_year + k) for k in (0, 1)])
young = young.rename(columns={"gsis_id": "player_id"})[["player_id", "season"]].astype({"season": int})
base = pd.concat([present, carried[carried.season <= CUR], young[young.season <= CUR]]).drop_duplicates()
base = base[base.season >= 2013].reset_index(drop=True)


def take(cols, prefix, shift, newp):
    idx = pd.MultiIndex.from_arrays([base.player_id, base.season - shift])
    got = full.reindex(idx)[[f"{prefix}_{c}" for c in cols]]
    got.columns = [f"{newp}_{c}" for c in cols]
    return got.reset_index(drop=True)


R_COLS = ["ppg", "games", "tgt_share", "car_share", "snap_pct", "opp_pg"]
X = pd.concat([base, take(E_COLS, "early", 0, "e"), take(R_COLS, "recent", 0, "rc"), take(P_COLS, "full", 1, "p1"),
               take(["ppg", "games"], "full", 2, "p2")], axis=1)
X["e_games"] = X.e_games.fillna(0)
X["p1_games"] = X.p1_games.fillna(0)
X["p2_games"] = X.p2_games.fillna(0)
info = pl.reindex(X.player_id)
bd = pd.to_datetime(info.birth_date.values, errors="coerce")
X["age"] = ((pd.to_datetime(X.season.astype(str) + "-09-01").values - bd.values) / np.timedelta64(1, "D") / 365.25)
X["exp"] = (X.season - pd.Series(info.rookie_season.values).fillna(pd.Series(info.draft_year.values))).clip(lower=0)
X["draft_pick"] = info.draft_pick.fillna(260).values
X["name"] = info.display_name.values
# position: latest seen in the stats, else the player file
lastpos = T.sort_values("season").groupby("player_id").pos.last()
X["pos"] = X.player_id.map(lastpos).fillna(pd.Series(info.position.values))
X = X[X.pos.isin(POS)].reset_index(drop=True)

# targets
nxt = lambda c, k: full.reindex(pd.MultiIndex.from_arrays([X.player_id, X.season + k]))[c].values
for k in (0, 1, 2, 3):
    prefix = "actual_late" if k == 0 else "actual_full"
    threshold = LATE_MIN if k == 0 else 8
    games = np.nan_to_num(nxt(prefix + "_games", k))
    ppg = nxt(prefix + "_ppg", k)
    X[f"g{k}"] = games
    X[f"q{k}"] = (games >= threshold).astype(float)
    X[f"actual_ppg{k}"] = np.nan_to_num(ppg)
    X[f"y{k}"] = np.where(games >= threshold, ppg, np.nan)

# recent minus full-window usage: the size of a role change
for c in ["ppg", "tgt_share", "car_share", "snap_pct", "opp_pg"]:
    X[f"rc_d_{c}"] = X[f"rc_{c}"] - X[f"e_{c}"]
X["rc_games"] = X.rc_games.fillna(0)
# players whose same-position teammate is out for the season (from injury_returns.py)
import json as _json
SEASON_GONE_MATES = set()
try:
    _io = _json.load(open(os.path.join(OUT, "injury_outlook.json")))
    _ids = pd.read_csv(ROOT + "/rookie/raw/db_playerids.csv", low_memory=False).dropna(subset=["sleeper_id", "gsis_id"])
    _s2g = dict(zip(_ids.sleeper_id.astype(int).astype(str), _ids.gsis_id))
    SEASON_GONE_MATES = {_s2g[k] for k, v in _io["outlook"].items()
                         if v["kind"] == "gain" and "out for the season" in v["text"] and k in _s2g}
    print("season-ending teammate adjustments:", len(SEASON_GONE_MATES))
except FileNotFoundError:
    pass
# age split at 27: free to rise before, only allowed to hold or fall after (monotone constraint),
# so sparse data on old players can't project a 36-year-old as flat or rising
X["age_young"] = X.age.clip(upper=27)
X["age_old"] = X.age.clip(lower=27)
X["exp_young"] = X.exp.clip(upper=6)
X["exp_old"] = X.exp.clip(lower=6)
FEATS = [c for c in X.columns if c.startswith(("e_", "rc_", "p1_", "p2_"))] + ["age_young", "age_old", "exp_young", "exp_old", "draft_pick"]
MONO = [-1 if f in ("age_old", "exp_old") else 0 for f in FEATS]
LAST_T = {0: LAST_FULL, 1: LAST_FULL - 1, 2: LAST_FULL - 2, 3: LAST_FULL - 3}
reg_kw = dict(max_iter=300, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=25, l2_regularization=1.0,
              monotonic_cst=MONO)

# Early historical folds can contain all-missing or constant columns.
# Select features using the training fold alone, preserving monotonic constraints.
class FoldModel:
    def __init__(self, cls, train, y, sample_weight):
        self.cols = [c for c in FEATS if train[c].nunique(dropna=True) > 1]
        if not self.cols:
            raise ValueError("No informative features in training fold")
        kw = dict(reg_kw, monotonic_cst=[MONO[FEATS.index(c)] for c in self.cols])
        self.model = cls(**kw).fit(train[self.cols], y, sample_weight=sample_weight)
    def predict(self, frame):
        return self.model.predict(frame[self.cols])
    def predict_proba(self, frame):
        return self.model.predict_proba(frame[self.cols])

cv_rows, preds = [], []
cur = X[X.season == CUR].copy()
OOF_ROWS = []
VALUE_ROWS = []

def calibration(y, pred):
    mu = float(y.mean())
    var = float(pred.var())
    slope = float(np.clip(y.cov(pred) / var, 0, 1)) if var > 1e-9 else 0.0
    return mu, slope

def replacement_at(season):
    pool = T[(T.season == season - 1) & (T.actual_full_games >= 8)].sort_values("actual_full_ppg", ascending=False)
    selected = set()
    for pos, count in (("QB", 12), ("RB", 24), ("WR", 24), ("TE", 12)):
        selected.update(pool[pool.pos == pos].head(count).player_id)
    selected.update(pool[~pool.player_id.isin(selected) & pool.pos.isin(["RB", "WR", "TE"])].head(36).player_id)
    return {pos: float(pool[(pool.pos == pos) & ~pool.player_id.isin(selected)].actual_full_ppg.iloc[0]) for pos in POS}

REPLACEMENT = {s: replacement_at(s) for s in range(2015, LAST_FULL + 1)}
for pos in POS:
    D = X[X.pos == pos]
    out = cur[cur.pos == pos][["player_id", "name", "pos", "age", "exp", "e_games", "e_ppg", "p1_ppg", "p1_games"]].copy()
    for h in (0, 1, 2, 3):
        tr = D[D.season <= LAST_T[h]]
        w = 0.5 ** ((LAST_T[h] - tr.season) / 6)
        healthy = tr[tr[f"y{h}"].notna()]
        # Walk-forward: even training labels must have finished before the prediction season.
        oof = pd.Series(np.nan, index=tr.index)
        oofq = pd.Series(np.nan, index=tr.index)
        calibrated = pd.Series(np.nan, index=tr.index)
        for s in sorted(tr.season.unique()):
            past = tr[tr.season + h < s]
            a = past[past[f"y{h}"].notna()]
            b = tr[tr.season == s]
            if len(a) < 100 or past[f"q{h}"].nunique() < 2 or s < 2015:
                continue
            fw = 0.5 ** ((s - 1 - h - past.season) / 6)
            m = FoldModel(HistGradientBoostingRegressor, a[FEATS], a[f"y{h}"], sample_weight=fw[a.index])
            c = FoldModel(HistGradientBoostingClassifier, past[FEATS], past[f"q{h}"], sample_weight=fw)
            raw_pred = pd.Series(m.predict(b[FEATS]), index=b.index)
            qpred = c.predict_proba(b[FEATS])[:, 1]
            # Calibrate using only previous folds whose outcomes are known at this date.
            prev = tr[(tr.season + h < s) & tr[f"y{h}"].notna() & oof.notna()]
            if len(prev) >= 50:
                mu_fold, slope_fold = calibration(prev[f"y{h}"], oof[prev.index])
                pred = mu_fold + slope_fold * (raw_pred - mu_fold)
                sd_fold = float((prev[f"y{h}"] - (mu_fold + slope_fold * (oof[prev.index] - mu_fold))).std())
            else:
                pred = raw_pred
                sd_fold = float((a[f"y{h}"] - m.predict(a[FEATS])).std())
            oof[b.index], oofq[b.index], calibrated[b.index] = raw_pred, qpred, pred
            healthy_games = past.loc[past[f"q{h}"] == 1, f"g{h}"].mean()
            partial_games = past.loc[past[f"q{h}"] == 0, f"g{h}"].mean()
            expected_games = qpred * healthy_games + (1 - qpred) * partial_games
            # Direct games challenger (includes zero and partial seasons).
            gm_model = FoldModel(HistGradientBoostingRegressor, past[FEATS], past[f"g{h}"], sample_weight=fw)
            direct_games = np.clip(gm_model.predict(b[FEATS]), 0, LAST_WEEK - MODEL_WEEK if h == 0 else 17)
            r = REPLACEMENT[s][pos]
            sd_fold = max(0.5, sd_fold)
            z = (pred - r) / sd_fold
            central = (pred - r).clip(lower=0)
            pv = expected_games * (central + 0.35 * (sd_fold * norm.pdf(z) + (pred - r) * norm.cdf(z) - central))
            actual = b[f"g{h}"] * (b[f"actual_ppg{h}"] - r).clip(lower=0)
            baseline = b.e_ppg.combine_first(b.p1_ppg).fillna(0)
            baseline_value = (baseline - r).clip(lower=0) * expected_games
            target = past[f"g{h}"] * (past[f"actual_ppg{h}"] - r).clip(lower=0)
            dm = FoldModel(HistGradientBoostingRegressor, past[FEATS], target, sample_weight=fw)
            direct_value = np.maximum(0, dm.predict(b[FEATS]))
            option = sd_fold * norm.pdf(z) + (pred - r) * norm.cdf(z)
            old_formula = qpred * healthy_games * option
            VALUE_ROWS.append(pd.DataFrame({"pos": pos, "h": h, "season": s, "player_id": b.player_id,
                                           "pred": pv, "actual": actual, "baseline": baseline_value,
                                           "games_pred": expected_games, "games_actual": b[f"g{h}"],
                                           "age": b.age, "early_games": b.e_games, "early_ppg": b.e_ppg,
                                           "prior_games": b.p1_games, "q_pred": qpred, "q_actual": b[f"q{h}"],
                                           "direct_games": direct_games, "direct_value": direct_value,
                                           "old_formula": old_formula, "central": expected_games * central,
                                           "full_upside": expected_games * option}))
        tested = healthy[calibrated[healthy.index].notna()]
        yv = tested[f"y{h}"]
        op = oof[tested.index]
        cal_oof = calibrated[tested.index]
        if len(tested) < 2:
            raise ValueError(f"Insufficient walk-forward data: {pos} h{h}")
        r2 = 1 - ((yv - op) ** 2).sum() / ((yv - yv.mean()) ** 2).sum()
        aq = oofq.notna()
        auc = roc_auc_score(tr.loc[aq, f"q{h}"], oofq[aq])
        games_q = tr.loc[tr[f"q{h}"] == 1, f"g{h}"].mean()
        partial_q = tr.loc[tr[f"q{h}"] == 0, f"g{h}"].mean()
        mu, slope = calibration(yv, op)
        res = yv - cal_oof
        OOF_ROWS.append(pd.DataFrame({"pos": pos, "h": h, "season": tested.season.values, "player_id": tested.player_id.values,
                                      "y": yv.values, "oof": op.values, "cal": cal_oof.values, "w": w[tested.index].values}))
        r2_cal = 1 - (res ** 2).sum() / ((yv - yv.mean()) ** 2).sum()
        bins = pd.qcut(cal_oof, 3, labels=False, duplicates="drop")
        lo = res.groupby(bins).quantile(0.1).reindex(range(3)).fillna(res.quantile(0.1))
        hi = res.groupby(bins).quantile(0.9).reindex(range(3)).fillna(res.quantile(0.9))
        edges = cal_oof.quantile([1 / 3, 2 / 3]).values
        cv_rows.append({"position": pos, "horizon": h, "train_rows": len(tr), "healthy_rows": len(healthy),
                        "r2_ppg": round(r2, 3), "r2_calibrated": round(r2_cal, 3), "slope": round(slope, 3), "auc_healthy": round(auc, 3),
                        "resid_sd": round(res.std(), 2), "games_if_healthy": round(games_q, 2)})
        # final fit and 2026 prediction
        m = FoldModel(HistGradientBoostingRegressor, healthy[FEATS], healthy[f"y{h}"], sample_weight=w[healthy.index])
        c = FoldModel(HistGradientBoostingClassifier, tr[FEATS], tr[f"q{h}"], sample_weight=w[tr.index])
        cp = cur[cur.pos == pos].copy()
        if h == 0:
            # rest of 2026: a teammate whose injury is season-ending is gone, so project as if absent
            gone = cp.player_id.isin(SEASON_GONE_MATES)
            cp.loc[gone, ["e_comp_absent", "e_comp_absent_long"]] = 0.0
        ppg = mu + slope * (m.predict(cp[FEATS]) - mu)
        b = np.digitize(ppg, edges)
        out[f"ppg{h}"] = ppg
        out[f"ppg{h}_p10"] = ppg + lo.reindex(b).values
        out[f"ppg{h}_p90"] = ppg + hi.reindex(b).values
        out[f"phealthy{h}"] = c.predict_proba(cp[FEATS])[:, 1]
        out[f"games{h}"] = games_q
        out[f"partial_games{h}"] = partial_q
    preds.append(out)

pd.concat(OOF_ROWS).to_parquet(f"{OUT}/projection_oof.parquet")
V = pd.concat(VALUE_ROWS, ignore_index=True)
V.to_parquet(f"{OUT}/valuation_oof.parquet", index=False)
def metrics(g):
    return pd.Series({"n": len(g), "rank_corr": g.central.corr(g.actual, method="spearman"),
                      "baseline_rank_corr": g.baseline.corr(g.actual, method="spearman"),
                      "mae": (g.central - g.actual).abs().mean(),
                      "baseline_mae": (g.baseline - g.actual).abs().mean(),
                      "games_mae": (g.games_pred - g.games_actual).abs().mean()})
summary = V.groupby(["pos", "h"]).apply(metrics).reset_index()
summary.to_csv(f"{OUT}/valuation_backtest.csv", index=False)
# Evaluate multi-year rankings on identical player/season cohorts where all three future horizons exist.
wide = V[V.h.between(1, 3)].pivot(index=["pos", "season", "player_id"], columns="h", values=["pred", "actual", "baseline"]).dropna()
for profile, weights in (("contender", [0.5, 0.25, 0.1]), ("rebuilder", [1.0, 0.9, 0.6])):
    result = pd.DataFrame({k: wide[k].mul(weights, axis=1).sum(axis=1) for k in ["pred", "actual", "baseline"]})
    print(profile, "1-3 year value rank correlation", result.pred.corr(result.actual, method="spearman"),
          "baseline", result.baseline.corr(result.actual, method="spearman"))
cv = pd.DataFrame(cv_rows)
cv.to_csv(f"{OUT}/projection_cv.csv", index=False)
P = pd.concat(preds)
P.to_csv(f"{OUT}/projections_2026.csv", index=False)
print(cv.to_string(index=False))
print(len(P), "players projected")
