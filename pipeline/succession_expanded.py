"""Experimental NFL-only estimates. No writes to player values or the original depth feed."""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

# Full-PPR scoring threshold and position-specific evidence available at the model cutoff.
RULES = {
    'QB': (16, 'att_pg', 'ypa', 'qb_rush_yds_pg'),
    'RB': (12, 'car_share', 'ypc', 'tgt_pg'),
    'WR': (12, 'tgt_share', 'yds_per_tgt', 'air_yds_pg'),
    'TE': (9, 'tgt_share', 'yds_per_tgt', 'rz_tgt_pg'),
}


def estimate(frame, players, ids, season):
    """Test only on later classes. A missing future season counts as a miss."""
    frame = frame.join(players, on='player_id')
    frame['age'] = frame.season - pd.to_datetime(frame.birth_date, errors='coerce').dt.year
    frame['capital'] = np.log1p(frame.draft_pick.fillna(270))
    actual = frame.set_index(['player_id', 'season'])
    results, report = {}, []
    for pos, (bar, role, efficiency, extra) in RULES.items():
        rows = frame.loc[(frame.pos == pos) & (frame.early_games >= 3) &
                         (frame.early_ppg < bar)].copy()
        if rows.empty:
            continue
        rows['gain'] = rows['recent_'+role] - rows['early_'+role]
        cols = ['age', 'capital', 'early_games', 'early_ppg', 'early_snap_pct',
                'early_'+role, 'early_'+efficiency, 'early_'+extra, 'gain', 'early_comp_absent']
        # No current contracts, end-of-season stats, or retroactive depth-chart revisions in training.
        for h in (1, 2):
            target = actual.reindex(pd.MultiIndex.from_arrays([rows.player_id, rows.season+h]))
            hit = ((target.actual_full_games >= 8) & (target.actual_full_ppg >= bar)).to_numpy()
            tests = []
            for year in range(2019, season+1):
                train = (rows.season + h < year).to_numpy()
                test = (rows.season == year).to_numpy()
                if year != season and year+h >= season:
                    continue
                if not test.any() or train.sum() < 60 or hit[train].sum() < 5 or hit[train].all():
                    continue
                def fit(features):
                    model = make_pipeline(SimpleImputer(strategy='median', keep_empty_features=True),
                                          StandardScaler(), LogisticRegression(C=0.2, max_iter=500))
                    model.fit(rows.loc[train, features], hit[train])
                    return model.predict_proba(rows.loc[test, features])[:, 1]
                prob = fit(cols)
                if year == season:
                    for gid, p in zip(rows.loc[test, 'player_id'], prob):
                        if gid in ids:
                            results.setdefault(ids[gid], {})[str(h)] = round(float(p), 4)
                else:
                    tests.append(pd.DataFrame(dict(p=prob, simple=fit(['gain']), hit=hit[test], year=year)))
            if tests:
                t = pd.concat(tests)
                best = t.sort_values('p', ascending=False).groupby('year').head(10)
                base = t.sort_values('simple', ascending=False).groupby('year').head(10)
                report.append(dict(pos=pos, h=h, start=int(t.year.min()), end=int(t.year.max()),
                                   n=len(t), picked=len(best), hits=int(best.hit.sum()),
                                   baseline=int(base.hit.sum()), rate=round(float(t.hit.mean()), 4),
                                   brier=round(float(((t.p-t.hit.astype(float))**2).mean()), 4)))
    return results, report


def contracts(path, ids, season):
    """Use scheduled base salary, never infer a cut or free agency from missing years."""
    if not path.exists():
        return {}
    rows = pd.read_parquet(path, columns=['gsis_id', 'season_history'])
    out = {}
    for gid, hist in rows.drop_duplicates('gsis_id').itertuples(index=False, name=None):
        if gid not in ids or hist is None:
            continue
        for entry in hist:
            if not isinstance(entry, dict) or str(entry.get('year')) not in (str(season), str(season+1), str(season+2)):
                continue
            salary = pd.to_numeric(entry.get('base_salary'), errors='coerce')
            team = str(entry.get('team') or '')
            if team and pd.notna(salary) and salary > 0:
                out.setdefault(ids[gid], {})[str(entry['year'])] = team
    return out


def build(work, meta):
    stats = work/'stats'
    yr = meta['season']
    frame = pd.read_parquet(stats/'features.parquet')
    players = pd.read_csv(stats/'raw/players.csv', usecols=['gsis_id', 'draft_pick', 'birth_date'])
    players = players.drop_duplicates('gsis_id').set_index('gsis_id')
    lookup = pd.read_csv(work/'rookie/raw/db_playerids.csv', usecols=['gsis_id', 'sleeper_id'],
                         dtype=str).dropna()
    ids = dict(zip(lookup.gsis_id, lookup.sleeper_id.str.replace(r'\.0$', '', regex=True)))
    live = pd.read_csv(stats/'proj/actual_values.csv', usecols=['player_id', 'sleeper_id'], dtype=str).dropna()
    ids.update(zip(live.player_id, live.sleeper_id))
    pred, report = estimate(frame, players, ids, yr)
    try:
        pay = contracts(stats/'raw/expanded_contracts.parquet', ids, yr)
    except Exception as exc:
        print('Contract coverage unavailable:', exc)
        pay = {}
    details = {}
    for gid, pid in ids.items():
        if gid in players.index:
            pick = players.at[gid, 'draft_pick']
            if pd.notna(pick) and pick > 0:
                details[pid] = {'pick': int(pick)}
    for r in frame.loc[(frame.season == yr) & (frame.early_games >= 1)].itertuples():
        if r.player_id in ids and r.pos in RULES:
            value = getattr(r, 'early_'+RULES[r.pos][2])
            if pd.notna(value):
                details.setdefault(ids[r.player_id], {})['eff'] = round(float(value), 2)
    return dict(pred=pred, report=report, details=details, pay=pay, week=meta.get('modelWeek'))


def publish(work, repo, meta):
    try:
        board = build(Path(work), meta)
        payload = json.dumps(board, allow_nan=False, separators=(',', ':'))
        (Path(work)/'site/expanded-forecast.json').write_text(json.dumps(board['pred']))
        print('Expanded forecasts:', len(board['pred']), 'tests:', len(board['report']), 'salary records:', len(board['pay']))
        return payload
    except Exception as exc:
        # Keep the site and the depth-only board available if any optional input fails.
        print('Expanded history unavailable:', exc)
        return '{}'
