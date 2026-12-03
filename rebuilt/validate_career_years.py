"""Career-year-specific prospective tests using permanently archived picks and outcomes.
No API crawl. Historical replacement varies by season; test relative slot quality,
not absolute equivalence to the site's waiver-adjusted player values.
"""
import json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression
root=Path('rebuilt/combined'); out=Path('rebuilt/year_validation'); out.mkdir(parents=True,exist_ok=True)
p=pd.read_csv(root/'picks.csv.gz',dtype={'player_id':str,'draft_id':str,'league_id':str})
o=pd.read_csv(root/'rookie_player_outcomes.csv.gz',dtype={'sleeper_id':str})
p=p.merge(o,left_on='player_id',right_on='sleeper_id',how='left',validate='many_to_one',suffixes=('','_nfl'))
p['rookie']=p.cls.eq(p.season)
p['share']=p.groupby('draft_id').rookie.transform('mean')
p['complete']=p.groupby('draft_id').pick_no.transform(lambda s:set(range(1,37)).issubset(set(s)))
valid=p.share.ge(.8)&p.complete&p.rounds.le(8)&p.teams.eq(12)&p.type.eq('linear')&p.pick_no.between(1,36)
q=p[valid&p.rookie].copy()
q['round_no']=(q.pick_no-1)//12+1
# Mapping audit separates unidentified rows in selected rookie drafts from all candidate rows.
coverage=[]
for year,g in p[p.pick_no.between(1,36)].groupby('season'):
    z=p[valid&p.season.eq(year)]
    coverage.append(dict(year=int(year),candidate_rows=len(g),accepted_drafts=z.draft_id.nunique(),
       accepted_rows=len(z),known_rookies=int(z.rookie.sum()),unmapped_rows=int(z.cls.isna().sum()),
       known_nonrookies=int((z.cls.notna()&~z.rookie).sum())))
pd.DataFrame(coverage).to_csv(out/'coverage.csv',index=False)
# Shrink fine slot curve toward a round-average baseline; compare preset weights, no holdout tuning.
# Train only if career year k has finished before the test draft.
tests=[]; estimates=[]; bounds=[]
for k in range(1,6):
    y=f'vor{k}'
    c=q[q.cls+k-1<=2025].groupby(['cls','pick_no'],as_index=False)[y].mean().dropna()
    for yr in sorted(c.cls.unique()):
        tr=c[c.cls+k-1<yr]; te=c[c.cls==yr]
        if tr.cls.nunique()<2: continue
        fit=tr.groupby('pick_no')[y].mean()
        if len(fit)<36:continue
        iso=IsotonicRegression(increasing=False,out_of_bounds='clip').fit(fit.index,fit)
        round_avg=tr.assign(r=(tr.pick_no-1)//12+1).groupby('r')[y].mean()
        for slot,actual in zip(te.pick_no,te[y]):
            base=float(round_avg.loc[(slot-1)//12+1]); pred=float(iso.predict([slot])[0])
            tests.append(dict(career_year=k,test_class=int(yr),train_classes=tr.cls.nunique(),pick=int(slot),actual=actual,round_baseline=base,iso=pred,blend50=(base+pred)/2))
    fit=c.groupby('pick_no')[y].mean()
    if len(fit)==36:
        iso=IsotonicRegression(increasing=False,out_of_bounds='clip').fit(fit.index,fit)
        for slot in range(1,37):
            estimates.append(dict(career_year=k,pick=slot,classes=int(c.cls.nunique()),mean=float(fit.loc[slot]),iso=float(iso.predict([slot])[0])))
    # Missing mappings: lower bound assigns zero VOR to unidentified accepted-draft rows, not known veterans.
    # Upper sensitivity uses the highest observed outcome for that career year in that class (not a formal bound).
    z=p[valid&(p.season+k-1<=2025)].copy()
    for (yr,slot),g in z.groupby(['season','pick_no']):
        matched=g[g.rookie][y].dropna()
        unknown=int(g.cls.isna().sum())
        if not len(matched):continue
        maxv=q.loc[q.cls.eq(yr),y].max()
        bounds.append(dict(career_year=k,cls=int(yr),pick=int(slot),matched=len(matched),unknown=unknown,
          known_mean=matched.mean(),zero_sensitivity=matched.sum()/(len(matched)+unknown),
          high_sensitivity=(matched.sum()+unknown*maxv)/(len(matched)+unknown)))
t=pd.DataFrame(tests);t.to_csv(out/'career_year_holdouts.csv',index=False)
pd.DataFrame(estimates).to_csv(out/'career_year_curves.csv',index=False)
pd.DataFrame(bounds).to_csv(out/'mapping_sensitivity.csv',index=False)
rows=[]
for (k,yr),g in t.groupby(['career_year','test_class']):
    rec=dict(career_year=int(k),test_class=int(yr),train_classes=int(g.train_classes.iloc[0]),slots=len(g))
    for m in ['round_baseline','iso','blend50']:
        rec[m+'_mae']=float((g[m]-g.actual).abs().mean())
    rows.append(rec)
pd.DataFrame(rows).to_csv(out/'holdout_summary.csv',index=False)
summary=[]
for k,g in t.groupby('career_year'):
    rec=dict(career_year=int(k),test_classes=sorted(map(int,g.test_class.unique())),rows=len(g))
    for m in ['round_baseline','iso','blend50']:
        rec[m+'_mae']=float((g[m]-g.actual).abs().mean())
    summary.append(rec)
(out/'audit.json').write_text(json.dumps(dict(scope='career-year realized production, not market prices; equal class weighting; preset models; not independent league samples',results=summary,limitations='Only 2+ completed training classes required, so early folds are exploratory. Year 4–5 may have no eligible tests. Unknown records are not automatically busts. No deployment.'),indent=2))
print((out/'audit.json').read_text())
print(pd.DataFrame(coverage).to_string(index=False))
