"""Run with python -m unittest discover -s tests."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import numpy as np
import pandas as pd

PIPE = Path(__file__).resolve().parents[1] / "pipeline"
sys.path.insert(0, str(PIPE))
from season_clock import completed_week
from feats import FEATS


class LateSeason(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.stats = self.root / "stats"
        self.stats.mkdir()
        self.env = dict(os.environ, WR_ROOT=str(self.root), WR_WEEK="", PYTHONPATH=str(PIPE))

    def execute(self, *args):
        return subprocess.check_output([sys.executable, *args], env=self.env, cwd=self.stats, text=True)

    def test_partial_and_postseason(self):
        schedule = [(2026, 'REG', w, str(w)+k) for w in range(1,19) for k in ('a','b')]
        df = pd.DataFrame(schedule, columns=['season','game_type','week','game_id'])
        games = self.root / 'games.csv'
        stats = self.root / 'stats.csv'
        df.to_csv(games, index=False)
        played = df.rename(columns={'game_type':'season_type'})
        for n in (29,30,32,33,34,36):
            mix = pd.concat([played.head(n), played.assign(season_type='POST')])
            mix.to_csv(stats, index=False)
            self.assertEqual(completed_week(stats,games), n//2)

    def test_calendar_and_cleanup(self):
        for week in (14,15,16,17,18):
            self.env['WR_WEEK'] = str(week)
            output = self.execute('-c','from wrconf import *; print(json.dumps([MODEL_WEEK,REST,PLAYOFF_WEEKS]))')
            self.assertEqual(json.loads(output), [min(16,week),max(0,17-week),list(range(week+1,18))])
        (self.stats/'week_proj.json').write_text('{}')
        self.execute(PIPE/'week_proj.py','predict','.','-','-','-')
        self.assertFalse((self.stats/'week_proj.json').exists())
        self.execute(PIPE/'playoff_proj.py','.','-','-')
        self.assertEqual(json.loads((self.stats/'playoff_proj.json').read_text()),{'weeks':[],'players':{}})

    def test_light_refresh(self):
        (self.stats/'raw').mkdir()
        path = self.stats/'week.json'
        path.write_text('{"week": 16}')
        games = pd.DataFrame(dict(season=[2026]*16,game_type='REG',week=17,home_score=10,away_score=9))
        for n in (15,16):
            games.head(n).to_csv(self.stats/'raw/games.csv',index=False)
            self.execute(PIPE/'season_clock.py','close-if-final')
            self.assertEqual(json.loads(path.read_text())['week'],16 if n==15 else 17)

    def test_short_training_tail(self):
        # No historical player has four games after Week 15. All four
        # positions must still get finite estimates, including one-game tails.
        rng = np.random.default_rng(5)
        frame = []
        for pos in FEATS:
            for i in range(32):
                record = dict(pos=pos, player_id=pos+str(i), name=pos, team='DET',
                              season=2026 if i==31 else 2025, early_games=11,
                              late_games=1, late_ppg=rng.normal(12,3))
                for feature in set().union(*FEATS.values()):
                    record['early_'+feature] = rng.normal()
                frame.append(record)
        pd.DataFrame({'sleeper_id':[1], 'gsis_id':['WR31']}).to_csv(self.stats/'ids.csv',index=False)
        (self.stats/'empty.json').write_text('[]')
        for w in (15,16,17,18):
            self.env['WR_WEEK'] = str(w)
            pd.DataFrame(frame).assign(late_games=max(1,17-w)).to_parquet(self.stats/'in.parquet')
            self.execute(PIPE/'score_2026.py','in.parquet','ids.csv','empty.json','empty.json','scores.csv')
            scores = pd.read_csv(self.stats/'scores.csv')
            self.assertEqual(set(scores.pos),set(FEATS))
            self.assertTrue(np.isfinite(scores.stat_signal).all())
