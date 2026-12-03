import pandas as pd,json
from pathlib import Path
p=Path('rebuilt/combined')
s=pd.read_csv(p/'slot_summary.csv')
w=pd.read_csv(p/'walk_forward.csv')
r=pd.read_csv(p/'career_retention.csv')
c=json.loads((p/'candidate_curves.json').read_text())
out={'candidate':{k:v for k,v in c.items() if k!='slots'},'holdout_classes':sorted(w.year.unique().tolist()),'holdout_rows':len(w),'retention_classes_min':int(r.classes.min()),'minimum_effective_players':float(s.effective_players.min()),'decision':'retain existing curves pending sufficient independent chronological validation and replacement-level comparison'}
if len(w):
    out['errors']={k:{'model_mae':float((g.actual-g.model).abs().mean()),'round_mae':float((g.actual-g.round_baseline).abs().mean())} for k,g in w.groupby('metric')}
(p/'audit.json').write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
