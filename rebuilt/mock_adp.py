"""Independent comparison using archived rookie mock-draft ranks, not individual draft picks."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

raw, dest = Path(sys.argv[1]), Path(sys.argv[2])
dest.mkdir(parents=True,exist_ok=True)
POS=['QB','RB','WR','TE']
STAR={'QB':6,'RB':12,'WR':12,'TE':6}
START={'QB':12,'RB':24,'WR':24,'TE':12}
def score(w):
    g=lambda c:w[c].fillna(0) if c in w else 0
    return (.04*g('passing_yards')+4*g('passing_tds')-g('passing_interceptions')
       +2*g('passing_2pt_conversions')+.1*g('rushing_yards')+6*g('rushing_tds')
       +2*g('rushing_2pt_conversions')+g('receptions')+.1*g('receiving_yards')
       +6*g('receiving_tds')+2*g('receiving_2pt_conversions')+6*g('special_teams_tds')
       -2*(g('rushing_fumbles_lost')+g('receiving_fumbles_lost')+g('sack_fumbles_lost')))
frames=[]
for year in range(2017,2026):
    w=pd.read_csv(raw/f'week_{year}.csv',low_memory=False)
    w=w[(w.season_type=='REG')&w.position.isin(POS)].copy()
    w['pts']=score(w)
    frames.append(w[['player_id','season','week','position','pts']])
a=pd.concat(frames).groupby(['player_id','season'],as_index=False).agg(pos=('position','last'),games=('week','nunique'),pts=('pts','sum'))
a['ppg']=a.pts/a.games
a['rank']=a.groupby(['season','pos']).pts.rank(ascending=False,method='min')
a['peak_rank']=a.ppg.where(a.games>=8).groupby([a.season,a.pos]).rank(ascending=False,method='min')
a['star']=(a['rank']<=a.pos.map(STAR))&(a.games>=8)
a['start']=(a['rank']<=a.pos.map(START))&(a.games>=8)
a['peak_star']=a.peak_rank<=a.pos.map(STAR)
a['peak_hit']=a.peak_rank<=a.pos.map(START)
replacement={}
for year,g in a.groupby('season'):
    pool=g[g.games>=8].sort_values(['ppg','player_id'],ascending=[False,True])
    used=set()
    for pos,n in START.items():
        used.update(pool[pool.pos==pos].head(n).player_id)
    used.update(pool[~pool.player_id.isin(used)&pool.pos.isin(['RB','WR','TE'])].head(36).player_id)
    for pos in POS:
        x=pool[(pool.pos==pos)&~pool.player_id.isin(used)].ppg
        assert len(x), (year,pos)
        replacement[year,pos]=float(x.iloc[0])
a['replacement']=[replacement[s,p] for s,p in zip(a.season,a.pos)]
a['vor']=(a.ppg-a.replacement).clip(lower=0)*a.games
a.to_csv(dest/'nfl_player_seasons.csv.gz',index=False,compression={'method':'gzip','mtime':0})
ids=pd.read_csv(raw/'db_playerids.csv',low_memory=False)
ids=ids.dropna(subset=['sleeper_id','gsis_id']).copy()
ids['sleeper_id']=ids.sleeper_id.astype(int).astype(str)
players=pd.read_csv(raw/'players.csv',low_memory=False,usecols=['gsis_id','rookie_season'])
rook=players.dropna(subset=['gsis_id']).drop_duplicates('gsis_id').set_index('gsis_id').rookie_season
ids['cls']=ids.draft_year.fillna(ids.gsis_id.map(rook))
# Ambiguous ID mappings are not silently resolved.
ids=ids[ids.position.isin(POS)&ids.cls.between(2017,2025)]
ids=ids[~ids.sleeper_id.isin(ids.groupby('sleeper_id').gsis_id.nunique().loc[lambda x:x>1].index)]
ids=ids.drop_duplicates('sleeper_id')[['sleeper_id','gsis_id','name','position','cls','draft_ovr']]
ids['cls']=ids.cls.astype(int)
lookup=a.set_index(['player_id','season'])
cols=['games','pts','vor','star','start','peak_star','peak_hit']
for k in range(1,6):
    z=lookup.reindex(pd.MultiIndex.from_arrays([ids.gsis_id,ids.cls+k-1]))
    for c in cols:
        ids[f'{c}{k}']=z[c].fillna(0).to_numpy()
        ids.loc[ids.cls+k-1>2025,f'{c}{k}']=np.nan
for c in cols:
    ids['cum_'+c+'3']=ids[[f'{c}{i}' for i in range(1,4)]].sum(axis=1,min_count=3)
ids['tier']=np.select([ids.cum_star3>=2,(ids.cum_star3>=1)&(ids.cum_start3>=2),ids.cum_start3>=2,ids.cum_start3>=1,ids.cum_games3==0,ids.cum_vor3<=0],
 ['elite','star','hit','one_year_hit','no_production','bust'],default='depth')
ids.loc[ids.cls>2023,'tier']='incomplete'
ids.to_csv(dest/'rookie_player_outcomes.csv.gz',index=False,compression={'method':'gzip','mtime':0})

import io
import re
import urllib.request
import unicodedata
import time
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).lower()
    s=re.sub(r'[^a-z0-9 ]','',s)
    s=re.sub(r'\b(jr|sr|ii|iii|iv|v)$','',s).strip()
    return s.replace(' ','')
ids['key']=ids.name.map(norm)
# Exact normalized name+position+year matches only; ambiguous names remain unresolved.
unique=ids[~ids.duplicated(['cls','key','position'],keep=False)]
rows=[]
sources=[]
for year in range(2017,2024):
    url=f'https://fantasyfootballcalculator.com/adp/rookie/12-team/all/{year}'
    try:
        req=urllib.request.Request(url,headers={'User-Agent':'WarRoom-research/1.0'})
        with urllib.request.urlopen(req,timeout=30) as r:
            body=r.read().decode('utf-8',errors='replace')
        tables=pd.read_html(io.StringIO(body))
        t=next(t for t in tables if {'#','Name','Pos'}.issubset(t.columns))
        t=t[['#','Name','Pos']].rename(columns={'#':'mock_rank','Name':'mock_name','Pos':'position'})
        t['mock_rank']=pd.to_numeric(t.mock_rank,errors='coerce')
        t=t[t.mock_rank.notna()&t.position.isin(POS)].copy()
        t['cls']=year
        t['key']=t.mock_name.map(norm)
        t=t.merge(unique,on=['cls','key','position'],how='left',validate='many_to_one')
        rows.append(t)
        sources.append({'year':year,'url':url,'rows':len(t),'matched':int(t.sleeper_id.notna().sum())})
    except Exception as e:
        sources.append({'year':year,'url':url,'error':str(e)})
    time.sleep(1)
(dest/'mock_sources.json').write_text(json.dumps(sources,indent=2))
assert rows,'No archived ADP ranks fetched'
d=pd.concat(rows,ignore_index=True)
keep=['cls','mock_rank','mock_name','position','sleeper_id','cum_vor3','cum_start3','cum_peak_hit3','tier']
d[keep].to_csv(dest/'mock_outcome_matches.csv',index=False)
d=d[d.sleeper_id.notna()&d.mock_rank.between(1,36)].copy()
assert len(d)>0,'No matched ADP data'
d['band']=pd.cut(d.mock_rank,[0,3,6,12,24,36],labels=['1-3','4-6','7-12','13-24','25-36'])
d['peak_hit']=(d.cum_peak_hit3>0).astype(float)
d['sustained_hit']=(d.cum_start3>=2).astype(float)
d['star']=d.tier.isin(['elite','star']).astype(float)
metrics=['peak_hit','sustained_hit','star','cum_vor3']
class_bands=d.groupby(['cls','band'],observed=True)[metrics].mean().reset_index()
class_bands.to_csv(dest/'mock_class_bands.csv',index=False)
summary=class_bands.groupby('band',observed=True)[metrics].mean()
summary['classes']=class_bands.groupby('band',observed=True).cls.nunique()
summary.to_csv(dest/'mock_band_summary.csv')
# The outcomes from a training class must be fully known before the test draft.
test=[]
for year in sorted(d.cls.unique()):
    tr=class_bands[class_bands.cls+2<year]
    te=class_bands[class_bands.cls==year]
    if tr.cls.nunique()<3: continue
    for _,r in te.iterrows():
        same=tr[tr.band==r.band]
        if len(same)==0: continue
        test.append(dict(year=int(year),band=str(r.band),train_classes=same.cls.nunique(),
                         actual_vor=r.cum_vor3,pred_vor=same.cum_vor3.mean(),
                         actual_hit=r.sustained_hit,pred_hit=same.sustained_hit.mean()))
pd.DataFrame(test,columns=['year','band','train_classes','actual_vor','pred_vor','actual_hit','pred_hit']).to_csv(dest/'mock_walk_forward.csv',index=False)
print(summary.to_string())
print(json.dumps(sources,indent=2))
