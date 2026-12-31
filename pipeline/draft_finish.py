"""CTESPN 2026 placement games. Split undecided pairs, including tied games."""
import json
from pathlib import Path


def placement(rosters, raw, week):
    if week < 16 or len(rosters) != 12:
        return {}
    out = {}
    for w, mid, place in [(17, 1, 1), (17, 2, 3), (16, 3, 5)]:
        path = Path(raw)/f'matchups_{w}.json'
        if not path.exists():
            return {}
        pair = [m for m in (json.loads(path.read_text()) or []) if m.get('matchup_id') == mid]
        if len(pair) != 2:
            return {}
        a, b = sorted(pair, key=lambda m:m.get('points') or 0)
        lo, hi = 12-place, 13-place
        decided = week >= w and a.get('points') is not None and b.get('points') is not None and a['points'] < b['points']
        out[a['roster_id']] = [lo] if decided else [lo,hi]
        out[b['roster_id']] = [hi] if decided else [lo,hi]
    if len(out) != 6 or not set(out).issubset({r['roster_id'] for r in rosters}):
        return {}
    def order(roster):
        s = roster['settings']
        return (s['wins'] + (s.get('ties') or 0)/2, s['fpts'], s.get('fpts_decimal') or 0)
    for j, row in enumerate(sorted([r for r in rosters if r['roster_id'] not in out], key=order)):
        out[row['roster_id']] = [j+1]
    return out
