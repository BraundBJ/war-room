"""Compare candidate values on matched chronological forecasts. Do not auto-promote a model."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd

src, dest = sys.argv[1:3]
out = Path(dest)
v = pd.read_parquet(src)
methods = ["pred", "old_formula", "baseline", "direct_value", "central", "full_upside"]
v = v.dropna(subset=["actual", *methods]).copy()
v["cohort"] = np.select(
    [(v.age <= 24) & (v.early_games + v.prior_games < 12), v.age >= 29],
    ["young_limited_sample", "age_29_plus"], default="other")
rows = []
def measure(g, label, pos, h, cohort):
    for method in methods:
        y, p = g.actual, g[method]
        k = min(len(g), max(1, int(np.ceil(len(g)*0.1))))
        top = g.nlargest(k, method).actual.mean()
        rows.append(dict(split=label, position=pos, horizon=int(h), cohort=cohort, method=method,
                         n=len(g), mae=float((p-y).abs().mean()), bias=float((p-y).mean()),
                         rank_corr=float(p.corr(y, method="spearman")) if len(g)>2 else np.nan,
                         top_decile_actual=float(top), mean_actual=float(y.mean())))
v["holdout"] = v.season.eq(2025-v.h)
for label, frame in [("2018_2022",v[v.season.between(2018,2022)]),("latest_origin_holdout",v[v.holdout])]:
    for (pos,h), g in frame.groupby(["pos","h"]):
        measure(g,label,pos,h,"all")
        for cohort,c in g.groupby("cohort"):
            if len(c)>=20:
                measure(c,label,pos,h,cohort)
report = pd.DataFrame(rows)
report.to_csv(out/"valuation_validation.csv",index=False)
# Select an upside premium on completed labels strictly before the latest origin;
# evaluate that selection on the untouched latest eligible origin.
tuning=[]
for h, frame in v.groupby("h"):
    origin=2025-int(h)
    train=frame[frame.season+h<origin].copy()
    test=frame[frame.season==origin].copy()
    if len(train)<100 or len(test)<30:
        continue
    weights=[0.,0.15,0.35,0.60,1.]
    def predict(g,w): return g.central+w*(g.full_upside-g.central)
    # Squared error: these are expected values, and absolute error rewards predicting low when most
    # outcomes are zero (it targets the median, which is 0 for most player-seasons).
    best=min(weights,key=lambda w: ((predict(train,w)-train.actual)**2).mean())
    best_mae=min(weights,key=lambda w: (predict(train,w)-train.actual).abs().mean())
    tuning.append(dict(horizon=int(h),origin=origin,train_n=len(train),test_n=len(test),selected_upside=best,selected_upside_mae=best_mae,
                       tuned_rmse=float(np.sqrt(((predict(test,best)-test.actual)**2).mean())),
                       tuned_mae=float((predict(test,best)-test.actual).abs().mean()),
                       fixed_035_mae=float((test.pred-test.actual).abs().mean()),
                       mixture_games_mae=float((test.games_pred-test.games_actual).abs().mean()),
                       direct_games_mae=float((test.direct_games-test.games_actual).abs().mean()),
                       brier=float(((test.q_pred-test.q_actual)**2).mean())))
# Match all horizons on the same origin/player, not on different samples.
wide=v[v.h.between(1,3)].pivot(index=["pos","season","player_id"],columns="h",values=["actual",*methods]).dropna()
multi=[]
for name,w in [("contender",[.5,.25,.1]),("rebuilder",[1.,.9,.6])]:
    g=pd.DataFrame({m:wide[m].mul(w,axis=1).sum(axis=1) for m in ["actual",*methods]})
    for m in methods:
        multi.append(dict(profile=name,method=m,n=len(g),mae=float((g[m]-g.actual).abs().mean()),
                          rank_corr=float(g[m].corr(g.actual,method="spearman"))))
summary=dict(matched_rows=len(v),holdout_rows=int(v.holdout.sum()),tuning=tuning,multi_year=multi,
             scope="Pre-aging-adjustment horizon 0-3 forecasts; old_formula is an ablation, not a reproduction of the original site. No market or trade outcome claims.")
# Convert missing statistics to null for strict JSON.
def clean(x):
    if isinstance(x,dict): return {k:clean(a) for k,a in x.items()}
    if isinstance(x,list): return [clean(a) for a in x]
    if isinstance(x,float) and not np.isfinite(x): return None
    return x
(out/"valuation_validation.json").write_text(json.dumps(clean(summary),indent=2,allow_nan=False))
print(json.dumps(clean(summary),indent=2,allow_nan=False))
