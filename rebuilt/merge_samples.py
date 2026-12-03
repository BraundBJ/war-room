"""Merge archived Sleeper picks by unique draft and pick, not by sample counts."""
import sys
import pandas as pd
parts=[pd.read_csv(f,dtype={'draft_id':str,'league_id':str,'league_chain':str,'player_id':str}) for f in sys.argv[2:]]
d=pd.concat(parts,ignore_index=True)
cols=['draft_id','pick_no']
assert not (d.groupby(cols,dropna=False).player_id.nunique(dropna=False)>1).any(), 'Conflicting player IDs; inspect before merging'
d=d.drop_duplicates(cols).sort_values(['season','draft_id','pick_no'])
assert len(d)>0
d.to_csv(sys.argv[1],index=False,compression={'method':'gzip','mtime':0})
print('Unique picks:',len(d),'drafts:',d.draft_id.nunique(),'league-season IDs:',d.league_id.nunique())
print(d.groupby('season').draft_id.nunique().to_string())
