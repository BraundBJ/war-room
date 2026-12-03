"""Add position summaries from the frozen, pseudonymized real-draft research archive."""
import json,sys
from pathlib import Path
import pandas as pd
root=Path(sys.argv[1])
dest=Path('data/rookie_study_v2.json')
p=pd.read_csv(root/'picks.csv.gz',dtype={'player_id':str,'draft_id':str})
o=pd.read_csv(root/'rookie_player_outcomes.csv.gz',dtype={'sleeper_id':str})
p=p.merge(o,left_on='player_id',right_on='sleeper_id',how='left',validate='many_to_one',suffixes=('','_nfl'))
p['rookie']=p.cls.eq(p.season)
p['share']=p.groupby('draft_id').rookie.transform('mean')
p['complete']=p.groupby('draft_id').pick_no.transform(lambda s:set(range(1,37)).issubset(set(s)))
q=p[p.share.ge(.8)&p.complete&p.rounds.le(8)&p.teams.eq(12)&p.type.eq('linear')&p.pick_no.between(1,36)&p.rookie&p.cls.between(2019,2023)].copy()
q['pos']=q.position.where(q.position.isin(['QB','RB','WR','TE']),q.position_nfl)
q['round']=(q.pick_no-1)//12+1
q['peak_hit']=(q.cum_peak_hit3>0).astype(float)
q['sustained_hit']=(q.cum_start3>=2).astype(float)
q['sustained_star']=q.tier.isin(['elite','star']).astype(float)
q['bust_or_no_production']=q.tier.isin(['bust','no_production']).astype(float)
fields=['peak_hit','sustained_hit','sustained_star','bust_or_no_production','cum_vor3']
study=json.loads(dest.read_text())
assert len(q)==study['matchedPicks'],(len(q),study['matchedPicks'])
rows=[]
for (r,pos),g in q.groupby(['round','pos']):
    c=g.groupby('cls')[fields].mean()
    rows.append(dict(round=int(r),pos=pos,classes=len(c),picks=len(g),**{k:float(v) for k,v in c.mean().items()}))
study['positions']=rows
dest.write_text(json.dumps(study,indent=2,allow_nan=False)+'\n')
print('position summaries',len(rows))
