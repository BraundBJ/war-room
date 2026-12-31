"""Run with python -m unittest discover -s tests -p test_succession_expanded.py."""
import unittest
import json
import pandas as pd
from pipeline.succession_expanded import estimate, RULES


class ExpandedTests(unittest.TestCase):
    def test_only_completed_classes_train_each_window(self):
        records, info, ids = [], {}, {}
        for pos, (bar, role, efficiency, extra) in RULES.items():
            for i in range(24):
                gid = pos+str(i)
                ids[gid] = 's'+gid
                info[gid] = dict(draft_pick=i+1, birth_date='1995-01-01')
                for year in range(2012, 2027):
                    records.append(dict(player_id=gid, season=year, pos=pos, early_games=5, early_ppg=i/3,
                        early_snap_pct=.5, early_comp_absent=0, actual_full_games=10,
                        actual_full_ppg=bar+1 if i%3==0 else 1,
                        **{'early_'+role: .2,'recent_'+role: .25,'early_'+efficiency: 4,'early_'+extra: 3}))
        frame = pd.DataFrame(records)
        players = pd.DataFrame.from_dict(info, orient='index')
        pred, reports = estimate(frame, players, ids, 2026)
        self.assertEqual(len(reports),8)
        self.assertTrue(all(r['end']+r['h'] == 2025 for r in reports))
        self.assertTrue(all(0 < p['1'] < 1 and 0 < p['2'] < 1 for p in pred.values()))
        self.assertEqual(len(pred),96)
        json.dumps([pred,reports],allow_nan=False)
        frame.loc[frame.season==2026,'actual_full_ppg'] = 99
        self.assertEqual((pred,reports),estimate(frame,players,ids,2026))
