import unittest
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"pipeline"))
from succession import build


class Succession(unittest.TestCase):
    def setUp(self):
        self.data = {"meta":{"season":2026, "throughWeek":15, "refreshed":"2026-12-19T08:00Z"},
                     "players":[{"id":"2","w26":[[w,0,.33,.10,0] for w in range(11,16)]}]}
        self.p = {str(i):dict(full_name=f"Player {i}", depth_chart_order=i, team="PHI", position="RB")
                  for i in range(1,4)}

    def board(self, old=None):
        return build(self.data, self.p, "PHI|1|2|Usage|Check volume.", old)

    def player(self, old=None, pid="2"):
        return next(x for x in self.board(old)["players"] if x["id"] == pid)

    def test_injuries(self):
        self.p["1"]["injury_status"] = "Questionable"
        self.assertFalse(self.player()["signals"])
        self.p["1"]["injury_status"] = "Out"
        self.assertEqual(self.player()["signals"], ["Injury cover"])
        self.assertFalse(self.player(pid="3")["signals"])
        self.p["2"]["injury_status"] = "IR"
        self.assertFalse(self.player()["signals"])
        self.assertEqual(len(self.player(pid="3")["opening"]), 2)

    def test_shift(self):
        old = self.board()
        self.p["2"]["depth_chart_order"] = 1
        self.p["1"]["depth_chart_order"] = 2
        self.assertFalse(self.player()["signals"])
        for day in range(20,29):
            self.data["meta"]["refreshed"] = f"2026-12-{day}T08:00Z"
            self.assertEqual("Promotion" in self.player(old)["signals"], day<28)
            old = self.board(old)

    def test_small_samples_and_offseason(self):
        games = self.data["players"][0]["w26"]
        games[-1][2:4] = [.85,.58]
        self.assertFalse(self.player()["signals"])
        games[-2][2:4] = [.77,.41]
        self.assertEqual(self.player()["signals"], ["Snaps up", "Carries up"])
        self.data["meta"]["offseason"] = True
        self.assertFalse(self.player()["signals"])

    def test_transactions(self):
        old = self.board()
        self.data["meta"].update(refreshed="2026-12-20T09:00Z",offseason=True)
        self.p["1"]["team"] = "NYJ"
        self.assertEqual(self.player(old)["signals"], ["Departure"])
        self.p["2"].update(team="DEN", depth_chart_order=1)
        self.assertNotIn("note", self.player(old))
        self.assertFalse(self.player(old)["signals"])
