"""Regression checks for late-season volatility in multiyear valuations."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
from aging_level import season_level


class AgingLevel(unittest.TestCase):
    def test_one_week_does_not_reprice_established_starters(self):
        frame = pd.DataFrame({
            "e_games": [15, 8], "e_ppg": [18.2, 14.0],
            "p1_games": [16, 0], "p1_ppg": [20.0, np.nan],
            "ppg1_model": [15.0, 10.0], "ppg0": [8.8, 20.0],
        }, index=[9, 3])
        for tail in (0.0, 30.0, np.nan):
            with self.subTest(tail=tail):
                got = season_level(frame.assign(ppg0=tail, ppg0_model=tail))
                pd.testing.assert_series_equal(got, frame.e_ppg, check_names=False)

    def test_short_histories_fill_only_the_missing_games(self):
        frame = pd.DataFrame({
            "e_games": [2, 1, 0, 0, 4], "e_ppg": [20, 20, np.nan, np.nan, 0],
            "p1_games": [16, 2, 10, 0, 4], "p1_ppg": [12, 14, 11, np.nan, 10],
            "ppg1_model": [7, 8, 5, 9, 12],
        })
        np.testing.assert_allclose(season_level(frame), [14, 11, 11, 9, 5])

    def test_bad_inputs_do_not_poison_age_models(self):
        frame = pd.DataFrame({
            "e_games": [8], "e_ppg": [np.nan], "p1_games": [1],
            "p1_ppg": [np.inf], "ppg1_model": [8.0],
        })
        self.assertEqual(season_level(frame).item(), 8)
        with self.assertRaises(ValueError):
            season_level(frame.assign(ppg1_model=np.nan))

    def test_age_pass_keeps_the_week_separate_from_all_five_years(self):
        # One starter stays healthy, the other retires. Both outcomes are needed
        # at each horizon for the fitted survival model.
        games, players = [], []
        for pos in ("QB", "RB", "WR", "TE"):
            for years in (1, 6):
                pid = f"{pos}-{years}"
                players.append((pid, "1992-04-01"))
                games.extend((pid, s, "REG", pos, w, 12)
                             for s in range(2020, 2020 + years) for w in range(1, 9))
        frame = pd.DataFrame(dict(name="Test", pos="RB", age=30.0, e_games=15,
                                  e_ppg=18.0, p1_games=16, p1_ppg=16.0, ppg0=[1.0, 30.0]))
        for h in range(1, 6):
            frame[f"ppg{h}"] = 25.0
            frame[f"ppg{h}_p10"] = 15.0
            frame[f"ppg{h}_p90"] = 35.0
            frame[f"phealthy{h}"] = 0.99
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            cols = ["player_id", "season", "season_type", "position", "week", "receptions"]
            pd.DataFrame(games, columns=cols).to_csv(root / "week_2020.csv", index=False)
            pd.DataFrame(players, columns=["gsis_id", "birth_date"]).to_csv(root / "players.csv", index=False)
            path = root / "projections.csv"
            frame.to_csv(path, index=False)
            script = Path(__file__).resolve().parents[1] / "pipeline" / "age_cliffs.py"
            subprocess.run([sys.executable, "-I", script, root, path], check=True, stdout=subprocess.DEVNULL)
            result = pd.read_csv(path)
        np.testing.assert_allclose(result.ppg0, [1.0, 30.0])
        self.assertLess(result.ppg1.iloc[0], 25)
        self.assertLess(result.phealthy1.iloc[0], 0.99)
        for col in frame.filter(regex=r"^(ppg|phealthy)[1-5]"):
            self.assertEqual(result[col].iloc[0], result[col].iloc[1], col)
