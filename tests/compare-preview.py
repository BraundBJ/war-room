import json, pathlib, statistics
old=json.load(open('tests/baseline-2026-12-02.json'))
d=json.load(open('preview/work/site/data.json'))
p={str(x['id']):x for x in d['players']}
for i,k in enumerate(['c','rb']):
 ids=[x for x in p if x in old['players'] and old['players'][x][i] is not None and p[x][k] is not None]
 a=sorted(ids,key=lambda x:(-old['players'][x][i],x)); b=sorted(ids,key=lambda x:(-p[x][k],x))
 ar={x:j+1 for j,x in enumerate(a)}; br={x:j+1 for j,x in enumerate(b)}
 print(k,'matched',len(ids),'top20 overlap',len(set(a[:20])&set(b[:20])),'median top100 rank shift',statistics.median(abs(ar[x]-br[x]) for x in a[:100]))
 print('new top 20',[(p[x]['n'],ar[x],br[x],old['players'][x][i],p[x][k]) for x in b[:20]])
 print('largest top100 shifts',[(p[x]['n'],ar[x],br[x]) for x in sorted(set(a[:100]+b[:100]),key=lambda x:-abs(ar[x]-br[x]))[:15]])
for i,k in enumerate(['c','rb']):
 q=[(x['id'],old['picks'][x['id']][i],x[k]) for x in d['picks'] if x['id'] in old['picks']]
 print(k,'pick count',len(q),'median old/new',statistics.median(x[1] for x in q),statistics.median(x[2] for x in q))
assert len(p)>300
