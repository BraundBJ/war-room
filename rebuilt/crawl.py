#!/usr/bin/env python3
"""Sleeper rookie-draft crawler. Standard library only; no installs needed.

Finds 12-team dynasty leagues (1QB, full PPR, no TE premium), then stores every
short draft (rookie-draft candidates) and its picks in a SQLite file. Safe to stop
with Ctrl-C and restart: it resumes where it left off.

Usage:
  python3 crawl_sleeper.py --seed-user YOUR_SLEEPER_USERNAME
  python3 crawl_sleeper.py --seed-league 1234567890 --target 50000 --rate 600

Discovery strategy (keeps the call count down):
  1. For each user, list their leagues for a few seasons (default 2024, 2022 and 2019).
  2. For each qualifying league, walk previous_league_id back to 2017, since one
     dynasty league is one league_id per season.
  3. Pull drafts and picks for every qualifying league-season 2017-2024.
  4. Pull league members from qualifying leagues to find more users.

Sleeper asks clients to stay under 1000 calls/minute; default is 600.
"""
import argparse
import json
import os
import random
import signal
import sqlite3
import sys
import threading
import time
import urllib.error
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor

API = os.environ.get("SLEEPER_API", "https://api.sleeper.app/v1")
DRAFT_SEASONS = set(range(2017, 2026))
MAX_ROOKIE_ROUNDS = 8  # startups run 15+ rounds; rookie drafts are short

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(
  user_id TEXT PRIMARY KEY, done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS leagues(
  league_id TEXT PRIMARY KEY, season INTEGER, qualifies INTEGER, reason TEXT,
  name TEXT, prev_league_id TEXT, total_rosters INTEGER,
  scoring TEXT, roster_positions TEXT, raw BLOB,
  prev_done INTEGER DEFAULT 0, drafts_done INTEGER DEFAULT 0, users_done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS drafts(
  draft_id TEXT PRIMARY KEY, league_id TEXT, season INTEGER, type TEXT, status TEXT,
  rounds INTEGER, teams INTEGER, player_type INTEGER, start_time INTEGER,
  draft_order TEXT, slot_to_roster TEXT, picks_done INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS picks(
  draft_id TEXT, pick_no INTEGER, round INTEGER, draft_slot INTEGER,
  player_id TEXT, picked_by TEXT, roster_id INTEGER, position TEXT,
  years_exp TEXT, first_name TEXT, last_name TEXT,
  PRIMARY KEY(draft_id, pick_no));
CREATE INDEX IF NOT EXISTS ix_leagues_q ON leagues(qualifies, season);
CREATE INDEX IF NOT EXISTS ix_drafts_league ON drafts(league_id);
"""


class RateLimiter:
    def __init__(self, per_minute):
        self.interval = 60.0 / per_minute
        self.lock = threading.Lock()
        self.next_at = time.monotonic()

    def wait(self):
        with self.lock:
            now = time.monotonic()
            at = max(now, self.next_at)
            self.next_at = at + self.interval
        delay = at - time.monotonic()
        if delay > 0:
            time.sleep(delay)


STOP = threading.Event()
CALLS = {"ok": 0, "404": 0, "err": 0}


def get(path, limiter, tries=6):
    url = API + path
    for attempt in range(tries):
        if STOP.is_set():
            return None
        limiter.wait()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "rookie-draft-study/1.0"})
            with urllib.request.urlopen(req, timeout=25) as r:
                body = r.read()
            CALLS["ok"] += 1
            return json.loads(body) if body else None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                CALLS["404"] += 1
                return None
            if e.code == 429 or e.code >= 500:
                time.sleep(min(60, 2 ** attempt + random.random()))
                continue
            CALLS["err"] += 1
            return None
        except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError):
            time.sleep(min(30, 2 ** attempt + random.random()))
    CALLS["err"] += 1
    return None


def qualify(lg):
    """Return (ok, reason). Format filter for the study."""
    s = lg.get("settings") or {}
    sc = lg.get("scoring_settings") or {}
    rp = lg.get("roster_positions") or []
    if s.get("type") != 2:
        return False, "not dynasty"
    if lg.get("total_rosters") != 12:
        return False, "not 12 teams"
    if float(sc.get("rec") or 0) != 1.0:
        return False, "not full PPR"
    if float(sc.get("bonus_rec_te") or 0) != 0:
        return False, "TE premium"
    if "SUPER_FLEX" in rp or rp.count("QB") != 1:
        return False, "not 1QB"
    return True, "ok"


def league_row(lg):
    ok, reason = qualify(lg)
    sc = lg.get("scoring_settings") or {}
    keep = {k: sc.get(k) for k in ("rec", "bonus_rec_te", "pass_td", "pass_int", "rec_yd", "rush_yd")}
    raw = zlib.compress(json.dumps(lg).encode()) if ok else None
    return (str(lg["league_id"]), int(lg.get("season") or 0), int(ok), reason, lg.get("name"),
            lg.get("previous_league_id"), lg.get("total_rosters"), json.dumps(keep),
            json.dumps(lg.get("roster_positions") or []), raw)


def insert_leagues(db, leagues):
    rows = [league_row(lg) for lg in leagues if lg and lg.get("league_id")]
    db.executemany("""INSERT OR IGNORE INTO leagues(league_id, season, qualifies, reason, name,
        prev_league_id, total_rosters, scoring, roster_positions, raw)
        VALUES (?,?,?,?,?,?,?,?,?,?)""", rows)


def insert_drafts(db, league_id, drafts):
    for d in drafts or []:
        st = d.get("settings") or {}
        db.execute("""INSERT OR IGNORE INTO drafts(draft_id, league_id, season, type, status, rounds,
            teams, player_type, start_time, draft_order, slot_to_roster)
            VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                   (str(d["draft_id"]), league_id, int(d.get("season") or 0), d.get("type"),
                    d.get("status"), st.get("rounds"), st.get("teams"), st.get("player_type"),
                    d.get("start_time"), json.dumps(d.get("draft_order")),
                    json.dumps(d.get("slot_to_roster_id"))))


def insert_picks(db, draft_id, picks):
    rows = []
    for p in picks or []:
        m = p.get("metadata") or {}
        rows.append((draft_id, p.get("pick_no"), p.get("round"), p.get("draft_slot"),
                     p.get("player_id"), p.get("picked_by"), p.get("roster_id"),
                     m.get("position"), m.get("years_exp"), m.get("first_name"), m.get("last_name")))
    db.executemany("INSERT OR IGNORE INTO picks VALUES (?,?,?,?,?,?,?,?,?,?,?)", rows)


def rookie_draft_count(db):
    return db.execute(f"""SELECT COUNT(*) FROM drafts d JOIN leagues l USING(league_id)
        WHERE l.qualifies=1 AND d.picks_done=1 AND d.status='complete'
        AND d.season IN ({','.join(map(str, DRAFT_SEASONS))})""").fetchone()[0]


def run_batch(pool, fn, items):
    return list(pool.map(fn, items)) if items else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="sleeper_rookie.db")
    ap.add_argument("--seed-user", action="append", default=[])
    ap.add_argument("--seed-league", action="append", default=[])
    ap.add_argument("--seed-draft-file", help="CSV with draft_id column; resolve draft to a league")
    ap.add_argument("--user-seasons", default="2024,2022,2019",
                    help="seasons to list each user's leagues for")
    ap.add_argument("--target", type=int, default=50000,
                    help="stop after this many qualifying rookie-candidate drafts")
    ap.add_argument("--rate", type=int, default=600, help="max calls per minute (keep < 1000)")
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--batch", type=int, default=80)
    ap.add_argument("--max-minutes", type=float, default=60)
    a = ap.parse_args()
    if a.rate >= 1000 and "api.sleeper.app" in API:
        sys.exit("Keep --rate under 1000; Sleeper may block your IP above that.")

    signal.signal(signal.SIGINT, lambda *_: (print("\nStopping after current batch..."), STOP.set()))
    signal.signal(signal.SIGTERM, lambda *_: STOP.set())
    db = sqlite3.connect(a.db)
    db.executescript(SCHEMA)
    lim = RateLimiter(a.rate)
    pool = ThreadPoolExecutor(max_workers=a.workers)
    user_seasons = [int(x) for x in a.user_seasons.split(",")]

    for name in a.seed_user:
        u = get(f"/user/{name}", lim)
        if not u:
            sys.exit(f"Sleeper user '{name}' not found.")
        db.execute("INSERT OR IGNORE INTO users(user_id) VALUES (?)", (u["user_id"],))
    if a.seed_draft_file:
        import csv
        with open(a.seed_draft_file) as f:
            for row in csv.DictReader(f):
                d = get("/draft/" + row["draft_id"], lim)
                if d and d.get("league_id"):
                    a.seed_league.append(str(d["league_id"]))
        print("Resolved seed league count:", len(set(a.seed_league)), flush=True)
    for lid in sorted(set(a.seed_league)):
        lg = get(f"/league/{lid}", lim)
        if not lg:
            print("Seed unavailable:", lid, flush=True)
            continue
        print("Seed", lid, "season", lg.get("season"), "qualifies", qualify(lg), flush=True)
        insert_leagues(db, [lg])
        for u in get(f"/league/{lid}/users", lim) or []:
            db.execute("INSERT OR IGNORE INTO users(user_id) VALUES (?)", (u["user_id"],))
    db.commit()
    if not db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
        sys.exit("Give at least one --seed-user or --seed-league.")

    t0, last_report = time.time(), 0
    timer = threading.Timer(a.max_minutes * 60, STOP.set)
    timer.daemon = True
    timer.start()
    while not STOP.is_set():
        n = rookie_draft_count(db)
        if time.time() - last_report > 30:
            nu = db.execute("SELECT COUNT(*), SUM(done) FROM users").fetchone()
            nl = db.execute("SELECT COUNT(*), SUM(qualifies) FROM leagues").fetchone()
            mins = (time.time() - t0) / 60
            print(f"[{mins:6.1f} min] drafts {n:,}/{a.target:,} | leagues {nl[0]:,} "
                  f"({nl[1] or 0:,} qualify) | users {nu[1] or 0:,}/{nu[0]:,} | "
                  f"calls ok {CALLS['ok']:,} 404 {CALLS['404']:,} err {CALLS['err']:,}", flush=True)
            last_report = time.time()
        if n >= a.target:
            print("Target reached.")
            break

        # 1. picks for candidate drafts
        rows = db.execute(f"""SELECT d.draft_id FROM drafts d JOIN leagues l USING(league_id)
            WHERE l.qualifies=1 AND d.picks_done=0 AND d.status='complete'
            AND d.season IN ({','.join(map(str, DRAFT_SEASONS))})
            AND (d.rounds <= {MAX_ROOKIE_ROUNDS} OR d.player_type = 1)
            LIMIT ?""", (a.batch,)).fetchall()
        if rows:
            ids = [r[0] for r in rows]
            for did, picks in zip(ids, run_batch(pool, lambda i: get(f"/draft/{i}/picks", lim), ids)):
                if picks is None:
                    STOP.set()
                    break
                insert_picks(db, did, picks)
                db.execute("UPDATE drafts SET picks_done=1 WHERE draft_id=?", (did,))
            db.commit()
            continue

        # 2. drafts for qualifying league-seasons
        rows = db.execute(f"""SELECT league_id FROM leagues WHERE qualifies=1 AND drafts_done=0
            AND season IN ({','.join(map(str, DRAFT_SEASONS))}) LIMIT ?""", (a.batch,)).fetchall()
        if rows:
            ids = [r[0] for r in rows]
            for lid, drafts in zip(ids, run_batch(pool, lambda i: get(f"/league/{i}/drafts", lim), ids)):
                if drafts is None:
                    STOP.set()
                    break
                insert_drafts(db, lid, drafts)
                db.execute("UPDATE leagues SET drafts_done=1 WHERE league_id=?", (lid,))
            db.commit()
            continue

        # 3. walk previous_league_id back for qualifying leagues
        rows = db.execute("""SELECT league_id, prev_league_id FROM leagues
            WHERE qualifies=1 AND prev_done=0 AND season > 2017 LIMIT ?""", (a.batch,)).fetchall()
        if rows:
            todo = [(lid, p) for lid, p in rows if p and p != "0"
                    and not db.execute("SELECT 1 FROM leagues WHERE league_id=?", (p,)).fetchone()]
            got = run_batch(pool, lambda t: get(f"/league/{t[1]}", lim), todo)
            insert_leagues(db, got)
            if any(g is None for g in got):
                STOP.set()
            if not STOP.is_set():
                db.executemany("UPDATE leagues SET prev_done=1 WHERE league_id=?", [(r[0],) for r in rows])
            db.commit()
            continue

        # 4. members of qualifying leagues -> new users
        rows = db.execute("""SELECT league_id FROM leagues WHERE qualifies=1 AND users_done=0
            ORDER BY season ASC, league_id LIMIT ?""", (a.batch,)).fetchall()
        if rows:
            ids = [r[0] for r in rows]
            for lid, members in zip(ids, run_batch(pool, lambda i: get(f"/league/{i}/users", lim), ids)):
                if members is None:
                    STOP.set()
                    break
                db.executemany("INSERT OR IGNORE INTO users(user_id) VALUES (?)",
                               [(m["user_id"],) for m in members or [] if m.get("user_id")])
                db.execute("UPDATE leagues SET users_done=1 WHERE league_id=?", (lid,))
            db.commit()
            continue

        # 5. list leagues for pending users
        rows = db.execute("SELECT user_id FROM users WHERE done=0 ORDER BY user_id LIMIT ?",
                          (max(1, a.batch // len(user_seasons)),)).fetchall()
        if not rows:
            print("Ran out of users to explore. Add more seeds to continue.")
            print("League coverage:", db.execute("SELECT season,qualifies,COUNT(*) FROM leagues GROUP BY season,qualifies").fetchall(), flush=True)
            break
        jobs = [(r[0], s) for r in rows for s in user_seasons]
        got = run_batch(pool, lambda j: get(f"/user/{j[0]}/leagues/nfl/{j[1]}", lim), jobs)
        if STOP.is_set() or any(g is None for g in got):
            STOP.set()
            break
        flat = [lg for leagues in got for lg in (leagues or []) if lg and lg.get("league_id")]
        # Safeguard: if a listing lacks settings, fetch the full league object
        thin = [lg["league_id"] for lg in flat
                if "scoring_settings" not in lg or "roster_positions" not in lg]
        full = {lg["league_id"]: lg for lg in run_batch(pool, lambda i: get(f"/league/{i}", lim), thin) if lg}
        if any(i not in full for i in thin):
            STOP.set()
            break
        insert_leagues(db, [full.get(lg["league_id"], lg) for lg in flat])
        db.executemany("UPDATE users SET done=1 WHERE user_id=?", [(r[0],) for r in rows])
        db.commit()

    db.commit()
    print(f"Done. Qualifying rookie-candidate drafts stored: {rookie_draft_count(db):,}")
    print(f"Send me {a.db} (or run export_picks.py on it to make a smaller CSV).")
    timer.cancel()
    pool.shutdown(wait=True, cancel_futures=True)
    db.close()
    print('API calls:', CALLS, flush=True)


if __name__ == "__main__":
    main()
