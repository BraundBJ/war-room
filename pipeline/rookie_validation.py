"""Independent NFL rookie outcomes, including zero and partial seasons.

Uses public nflverse data already downloaded by run.sh. NFL draft capital is
NOT fantasy ADP. Original fantasy draft rows are needed to compute revised
fantasy slot probabilities; this report does not substitute NFL pick numbers.
"""
import sys
from pathlib import Path
import numpy as np
import pandas as pd

feat, players, dest = sys.argv[1:4]
out = Path(dest)
T = pd.read_parquet(feat)
POS = ["QB","RB","WR","TE"]
STAR = {"QB":6,"RB":12,"WR":12,"TE":6}
START = {"QB":12,"RB":24,"WR":24,"TE":12}
pl = pd.read_csv(players, usecols=["gsis_id","display_name","position","draft_year","draft_pick","rookie_season"])
pl = pl.dropna(subset=["gsis_id"]).drop_duplicates("gsis_id")
pl["cls"] = pl.draft_year.fillna(pl.rookie_season)
pl = pl[pl.position.isin(POS) & pl.cls.between(2013,2023)].copy()
pl["cls"] = pl.cls.astype(int)
# Annual rank is calculated versus all NFL players, not just the rookie cohort.
a = T[T.season.between(2013,2025)].copy()
a["games"] = a.actual_full_games.fillna(0)
a["ppg"] = a.actual_full_ppg.fillna(0)
a["total"] = a.games*a.ppg
a["rank"] = a.groupby(["season","pos"]).total.rank(ascending=False,method="min")
a["star"] = (a["rank"]<=a.pos.map(STAR)) & (a.games>=8)
a["start"] = (a["rank"]<=a.pos.map(START)) & (a.games>=8)
# Peak-rate flags use only qualifying seasons and retain the old tier logic.
a["peak_rank"] = a.ppg.where(a.games>=8).groupby([a.season,a.pos]).rank(ascending=False,method="min")
a["peak_star"] = a.peak_rank<=a.pos.map(STAR)
a["peak_hit"] = a.peak_rank<=a.pos.map(START)
# Derive annual replacement from starting lineup configuration (1QB 2RB 2WR 1TE 3FLEX).
repl={}
for season,g in a.groupby("season"):
    pool=g[g.games>=8].sort_values("ppg",ascending=False)
    chosen=set()
    for pos,count in START.items():
        chosen.update(pool[pool.pos==pos].head(count).player_id)
    chosen.update(pool[~pool.player_id.isin(chosen)&pool.pos.isin(["RB","WR","TE"])].head(36).player_id)
    for pos in POS:
        x=pool[(pool.pos==pos)&~pool.player_id.isin(chosen)].ppg
        repl[season,pos]=float(x.iloc[0]) if len(x) else 0.
a["vor"] = (a.ppg - pd.Series([repl.get((s,p),0.) for s,p in zip(a.season,a.pos)],index=a.index)).clip(lower=0)*a.games
fields=["games","total","vor","star","start","peak_star","peak_hit"]
lookup=a.set_index(["player_id","season"])[fields]
for k in range(1,6):
    idx=pd.MultiIndex.from_arrays([pl.gsis_id,pl.cls+k-1])
    z=lookup.reindex(idx).reset_index(drop=True)
    for col in fields:
        pl[f"{col}{k}"]=z[col].fillna(0).to_numpy()
def summed(col,n):
    return pl[[f"{col}{k}" for k in range(1,n+1)]].astype(float).sum(axis=1)
pl["peak_star_3"]=summed("peak_star",3)>0
pl["peak_hit_3"]=summed("peak_hit",3)>0
pl["starter_seasons_3"]=summed("start",3)
pl["star_seasons_3"]=summed("star",3)
pl["cum_vor3"]=summed("vor",3)
pl["cum_games3"]=summed("games",3)
# Proposed sustained tiers; total-points ranks incorporate missed games.
pl["tier3"]=np.select(
    [pl.star_seasons_3>=2, (pl.star_seasons_3>=1)&(pl.starter_seasons_3>=2),
     pl.starter_seasons_3>=2, pl.starter_seasons_3>=1, pl.cum_games3==0, pl.cum_vor3<=0],
    ["elite","star","hit","one_year_hit","no_production","no_surplus"],default="depth")
pl["draft_bucket"]=pd.cut(pl.draft_pick.fillna(999),[0,32,64,100,150,224,260,1000],labels=["NFL R1","NFL R2","NFL 65-100","NFL 101-150","NFL 151-224","NFL 225-260","undrafted"])
# No incomplete five-year careers in attrition estimates.
mature=pl[pl.cls<=2021]
rows=[]
for (pos,bucket),g in pl.groupby(["position","draft_bucket"],observed=True):
    m=mature[(mature.position==pos)&(mature.draft_bucket==bucket)]
    rows.append(dict(position=pos,draft_bucket=str(bucket),n=len(g),peak_star=float(g.peak_star_3.mean()),peak_hit=float(g.peak_hit_3.mean()),
                     sustained_hit=float((g.starter_seasons_3>=2).mean()),star=float(g.tier3.isin(["elite","star"]).mean()),
                     one_year_hit=float((g.tier3=="one_year_hit").mean()),no_surplus=float(g.tier3.isin(["no_production","no_surplus"]).mean()),
                     mean_3yr_vor=float(g.cum_vor3.mean()),mature_n=len(m),
                     y4_y3=float(m.vor4.sum()/m.vor3.sum()) if m.vor3.sum()>0 else np.nan,
                     y5_y3=float(m.vor5.sum()/m.vor3.sum()) if m.vor3.sum()>0 else np.nan))
pl.to_csv(out/"rookie_outcomes.csv",index=False)
pd.DataFrame(rows).to_csv(out/"rookie_validation.csv",index=False)
print(pd.DataFrame(rows).to_string(index=False))
