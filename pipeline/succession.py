"""Build a public, NFL-only feed. Fantasy ownership is resolved locally by the page."""
from collections import defaultdict
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
from statistics import mean
from urllib.request import urlopen

POSITIONS = {"QB": 1, "RB": 1, "WR": 3, "TE": 1}
OUT = {"out", "ir", "pup", "suspended", "nfi", "injured reserve", "reserve/pup"}
FEED = "https://braundbj.github.io/war-room/succession.json"


def prior_board():
    # Read only the previous public NFL board. Fresh installs work without it.
    if os.getenv("GITHUB_REPOSITORY", "").lower() != "braundbj/war-room":
        return {}
    try:
        with urlopen(FEED, timeout=7) as response:
            old = json.loads(response.read(3_000_000))
        return old if old.get("schema") == 1 else {}
    except (OSError, ValueError, AttributeError) as error:
        print("No prior depth baseline:", error)
        return {}


def usage(player, week, season):
    rows = [r for r in player.get("w" + str(season)[-2:], [])
            if week-6 <= r[0] <= week and r[2] is not None]
    if len(rows) < 5 or rows[-1][0] < week-1 or rows[-2][0] < week-2:
        return {}
    before, recent = rows[-5:-2], rows[-2:]
    metrics = {}
    for key, col in (("snap", 2), ("share", 3)):
        if any(r[col] is None for r in before + recent):
            continue
        a, b = [[round(100*r[col]) for r in window] for window in (before, recent)]
        metrics[key] = [round(mean(a)), round(mean(b)), min(b)]
    return metrics


def build(data, people, notes, previous=None):
    meta = data["meta"]
    time = datetime.fromisoformat(meta["refreshed"].replace("Z", "+00:00"))
    week, season = meta["throughWeek"], meta["season"]
    in_season = (not meta.get("offseason") and
                 (time.year, time.month) >= (season, 9) and
                 (time.year, time.month) <= (season+1, 1))
    prev = previous or {}
    when = datetime.fromisoformat(prev.get("at", "1970-01-01T00:00Z").replace("Z","+00:00"))
    old = {r["id"]: r for r in prev.get("players", [])} if timedelta(0) < time-when <= timedelta(days=4) else {}
    stats = {p["id"]: p for p in data["players"]}
    watch = {}
    for line in notes.splitlines():
        if line.strip():
            team, lead, pid, reason, note = line.split("|", 4)
            watch[pid] = (team, lead, reason, note)
    groups = defaultdict(list)
    for pid, p in people.items():
        pos, team = p.get("position"), p.get("team")
        if pos not in POSITIONS or not team or not p.get("full_name"):
            continue
        rank = p.get("depth_chart_order")
        if not isinstance(rank, int) or not 0 < rank < 20 or p.get("depth_chart_position") in ("KR","PR"):
            rank = None
        if not rank and pid not in watch and not stats.get(pid, {}).get("w"+str(season)[-2:]):
            continue
        status = p.get("injury_status") or ""
        if str(p.get("status")).lower() in OUT:
            status = p["status"]
        blocked = status.lower() in OUT | {"na"} or str(p.get("status")).lower() in {"inactive","practice squad"}
        if blocked and not status:
            status = p.get("status")
        row = dict(id=pid, name=p["full_name"], team=team, pos=pos, depth=rank, status=status,
                   out=blocked, signals=[], **usage(stats.get(pid, {}), week, season))
        if pid in watch and watch[pid][0] == team:
            _, lead, reason, note = watch[pid]
            incumbent = people.get(lead, {})
            row.update(lead=incumbent.get("full_name"), reason=reason, note=note,
                       departed=bool(incumbent and incumbent.get("team") != team))
        groups[team, pos].append(row)

    players = []
    for (team, pos), room in groups.items():
        room.sort(key=lambda r: (r["depth"] or 99, r["name"]))
        players.extend(room)
        active = [r for r in room if r["depth"] and not r["out"]]
        for row in room:
            pid, rank, signs = row["id"], row["depth"], row["signals"]
            if row["out"]:
                continue
            prior = old.get(pid, {})
            same = prior.get("team") == team and prior.get("pos") == pos
            # Only actual rank changes count. Never infer a promotion from a missing entry.
            if same and rank and prior.get("depth") and rank <= POSITIONS[pos]+1:
                if prior["depth"] > rank:
                    row.update(was=prior["depth"], since=time.date().isoformat())
                elif prior["depth"] == rank and prior.get("since", "") >= (time-timedelta(days=7)).date().isoformat():
                    row.update(was=prior["was"], since=prior["since"])
                if "was" in row:
                    signs.append("Promotion")
            if row.get("departed") and not prior.get("departed") and same and prior.get("lead")==row["lead"]:
                row["exitDate"] = time.date().isoformat()
            elif same and row.get("departed") and prior.get("exitDate", "") >= (time-timedelta(days=7)).date().isoformat():
                row["exitDate"] = prior["exitDate"]
            if row.get("exitDate"):
                signs.append("Departure")
            if not in_season:
                continue
            if rank and rank > POSITIONS[pos] and row in active[:POSITIONS[pos]]:
                missing = [p["name"]+" ("+p["status"]+")" for p in room
                           if p["depth"] and p["depth"] < rank and p["out"]]
                if missing:
                    row["opening"] = missing
                    signs.append("Injury cover")
            a, b, low = row.get("snap", [0]*3)
            x, y, floor = row.get("share", [0]*3)
            if b >= 45 and b-a >= 15 and low-a >= 8:
                signs.append("Snaps up")
            if pos != "QB" and y >= (25 if pos == "RB" else 14) and y-x >= 7 and floor-x >= 3:
                signs.append("Carries up" if pos == "RB" else "Targets up")
    return dict(schema=1, at=meta["refreshed"], season=season, week=week, weekly=in_season,
                baseline=prev.get("at") if old else None, players=players)


def publish(work, repo):
    work, repo = Path(work), Path(repo)
    board = build(json.loads((work/"site/data.json").read_text()),
                  json.loads((work/"league/raw/players_nfl.json").read_text()),
                  (repo/"data/succession.psv").read_text(), prior_board())
    payload = json.dumps(board, separators=(",", ":"))
    (repo/"public/succession.json").write_text(payload)
    print("Succession board:", len(board["players"]), "players")
    return payload
