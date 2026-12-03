"""Archive analytical pick rows without manager identities or league names."""
import hashlib
import sqlite3
import sys
import pandas as pd
db=sqlite3.connect(sys.argv[1])
dest=sys.argv[2]
p=pd.read_sql_query("""
SELECT d.draft_id,d.league_id,d.season,d.type,d.rounds,d.teams,d.player_type,
p.pick_no,p.round,p.draft_slot,p.player_id,p.position,p.years_exp,
l.scoring,l.roster_positions
FROM picks p JOIN drafts d USING(draft_id) JOIN leagues l USING(league_id)
WHERE l.qualifies=1 AND d.status='complete' AND d.picks_done=1
ORDER BY d.season,d.draft_id,p.pick_no
""",db)
prev=dict(db.execute("SELECT league_id,prev_league_id FROM leagues"))
def root(x):
    seen=set()
    while prev.get(x) and prev[x]!='0' and x not in seen:
        seen.add(x)
        x=prev[x]
    return x
def key(x):
    return hashlib.sha256(str(x).encode()).hexdigest()[:24]
p['league_chain']=p.league_id.map(root).map(key)
p['league_id']=p.league_id.map(key)
p['draft_id']=p.draft_id.map(key)
assert len(p)>0,"No draft picks collected; do not publish empty sample"
p.to_csv(dest,index=False,compression={'method':'gzip','mtime':0})
print("Archived",len(p),"picks from",p.draft_id.nunique(),"drafts")
