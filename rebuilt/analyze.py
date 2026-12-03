"""Class-balanced rookie draft analysis with actual games and class-held-out curves."""
import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

raw, pickfile, dest = Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3])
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
p=pd.read_csv(pickfile,dtype={'player_id':str,'draft_id':str,'league_id':str,'league_chain':str})
p=p.merge(ids,left_on='player_id',right_on='sleeper_id',how='left',validate='many_to_one',suffixes=('','_nfl'))
p['rookie']=p.cls.eq(p.season)
p['unmatched']=p.cls.isna()
p['draft_share']=p.groupby('draft_id').rookie.transform('mean')
p['complete_3_rounds']=p.groupby('draft_id').pick_no.transform(lambda x: set(range(1,37)).issubset(set(x)))
p['valid']=p.draft_share.ge(.8)&p.complete_3_rounds&p.rounds.le(8)&p.teams.eq(12)&p.type.eq('linear')
p['pick_no']=pd.to_numeric(p.pick_no,errors='coerce')
cov=p.groupby('season').agg(rows=('player_id','size'),drafts=('draft_id','nunique'),unmatched=('unmatched','sum'),rookies=('rookie','sum'))
q=p[p.valid&p.rookie&p.pick_no.between(1,36)&p.cls.between(2017,2023)].copy()
# Each distinct class contributes one estimate per slot. No inference from count of repeated picks.
q['peak_hit']=(q.cum_peak_hit3>0).astype(float)
q['peak_star']=(q.cum_peak_star3>0).astype(float)
q['sustained_hit']=(q.cum_start3>=2).astype(float)
q['sustained_star']=q.tier.isin(['elite','star']).astype(float)
q['bust_or_no_production']=q.tier.isin(['bust','no_production']).astype(float)
metrics=['peak_hit','peak_star','sustained_hit','sustained_star','bust_or_no_production','cum_vor3','vor1','vor2','vor3']
assert len(q)>0,'No mature qualifying rookie drafts'
c=q.groupby(['cls','pick_no'])[metrics].mean().reset_index()
c.to_csv(dest/'class_slot.csv',index=False)
rng=np.random.default_rng(20261202)
rows=[]
for slot,g in c.groupby('pick_no'):
    sample=q[q.pick_no==slot]
    w=sample.player_id.value_counts()
    rec={'pick':int(slot),'classes':len(g),'draft_picks':len(sample),'unique_players':len(w),'effective_players':float(w.sum()**2/(w**2).sum()),'league_chains':sample.league_chain.nunique()}
    for m in metrics:
        x=g[m].to_numpy(float)
        rec[m]=float(x.mean())
        if len(x)>=4:
            boot=rng.choice(x,size=(3000,len(x)),replace=True).mean(axis=1)
            rec[m+'_lo'],rec[m+'_hi']=map(float,np.quantile(boot,[.025,.975]))
        rec[m+'_pick_weighted']=float(sample[m].mean())
    rows.append(rec)
summary=pd.DataFrame(rows)
summary.to_csv(dest/'slot_summary.csv',index=False)
cov.to_csv(dest/'coverage.csv')
# Same cohort in numerator/denominator for observed career retention.
m=q[q.cls<=2021].copy()
ret=[]
for slot,g in m.groupby('pick_no'):
    by=g.groupby('cls')[['vor3','vor4','vor5']].mean()
    means=by.mean()
    ret.append({'pick':int(slot),'classes':len(by),'year3':means.vor3,'year4':means.vor4,'year5':means.vor5,'ratio4':means.vor4/means.vor3 if means.vor3>0 else None,'ratio5':means.vor5/means.vor3 if means.vor3>0 else None})
pd.DataFrame(ret).to_csv(dest/'career_retention.csv',index=False)
# Walk-forward: a three-year outcome must be completed before the draft year being predicted.
tests=[]
for year in sorted(c.cls.unique()):
    tr=c[c.cls+2<year]; te=c[c.cls==year]
    if tr.cls.nunique()<3:continue
    for y in ['cum_vor3','sustained_hit','peak_hit']:
        fit=tr.groupby('pick_no')[y].mean()
        if len(fit)<3:continue
        iso=IsotonicRegression(increasing=False,out_of_bounds='clip').fit(fit.index.to_numpy(float),fit.to_numpy(float))
        pred=iso.predict(te.pick_no)
        round_avg=tr.assign(r=(tr.pick_no-1)//12).groupby('r')[y].mean()
        baseline=((te.pick_no-1)//12).map(round_avg)
        for slot,actual,model,base in zip(te.pick_no,te[y],pred,baseline):
            tests.append(dict(year=int(year),pick=int(slot),metric=y,actual=actual,model=model,round_baseline=base))
pd.DataFrame(tests,columns=['year','pick','metric','actual','model','round_baseline']).to_csv(dest/'walk_forward.csv',index=False)
# Candidate curves are exported but not deployed. Empirical years 4-5 use mature cohorts.
curves=[]
for y in ['vor1','vor2','vor3']:
    fit=summary.set_index('pick')[y].dropna()
    iso=IsotonicRegression(increasing=False,out_of_bounds='clip').fit(fit.index.to_numpy(float),fit.to_numpy(float))
    curves.append(iso.predict(np.arange(1,37)))
out={'status':'candidate_not_deployed','classes':sorted(map(int,c.cls.unique())),'min_classes_per_slot':int(summary.classes.min()),'matched_picks':len(q),'drafts':q.draft_id.nunique(),'league_chains':q.league_chain.nunique(),'unknown_pick_rows':int(p.unmatched.sum()),'source':'Sleeper snowball sample; not random','slots':[{'pick':i,'y1':float(curves[0][i-1]),'y2':float(curves[1][i-1]),'y3':float(curves[2][i-1])} for i in range(1,37)]}
(dest/'candidate_curves.json').write_text(json.dumps(out,indent=2))
print(json.dumps({k:v for k,v in out.items() if k!='slots'},indent=2))
