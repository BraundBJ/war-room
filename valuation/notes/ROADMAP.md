# War Room roadmap

Updated 2026-11-17.

## Done (Nov 15)
- Playoff odds follow league rules: 3 division winners and the next 2 best records get in, seeded 1-5 by record; seed 6 = most points for among the rest
- Projected playoff PPG (weeks 15-17) per player: PPG if he plays x opponent matchup; chance of playing shown separately (calibrated so healthy starters play 86% of weeks 15-17 games, the 2016-2025 rate)
- Team playoff lineup: each playoff week simulated 2,000 times with availability draws and bench substitution
- Contention window: projected lineup points and rank now, 2027, 2028, 2029 (League tab, Team page card)
- Daily value snapshots: pipeline/snapshot.py writes values/YYYY-MM-DD.json to the repo's `history` branch; pipeline/history_pack.py packs them into public/history.json each build
- Value over time chart in the player popup; 4-week move column and Buy low / Sell high lists (Signals tab), active once 14 days of history exist (about Nov 29). Buy low: market down 12%+ over 4 weeks while ours held 10+ points better; sell high the reverse
- Sell-by dates (Players, Team roster, player popup): season before the first 2028+ season under 60% of his best 2027+ season; "This offseason" for players near the age cliff whose 2027 is under half this season's pace
- Small-sample tag: real-value players with fewer than 6 full NFL games across 2025-26
- Retroactive trade grades: two-team trades re-scored at today's values (each team's own mode) and market; trade record table on the League tab
- Fix: young players' healthy chance can't fall faster year to year than the empirical age curve (Jeanty was 0.91 in 2028 then 0.41 in 2029 from per-horizon model noise)

## Done (Nov 17)
- League table: Future w/o picks (future value minus pick value), Now index and Future index (100 = league average), Direction (future index minus now index); "Vs league average" card on Team pages
- Projection tracker (pipeline/proj_track.py, history branch track/): saves each week's last pre-game projection per player, backfilled 2026 weeks 1-10 with a model trained only on 2016-2025, scores against Sleeper actual points and Sleeper's projections; panel at the bottom of This week. Live tracking starts week 11.

## Waiting on data
- Projection adjustments (decided Nov 17: wait for a few live weeks). Backtest weeks 1-9: our average miss 5.42 vs Sleeper 5.31, closer on 47%, players outscore our projection by about 0.7 points, 84% inside the 10th-90th range. Candidates: correct the 0.7-point under-projection; blend with Sleeper's projection (about 40% ours / 60% Sleeper gave 5.28 in the backtest).
- Model vs market check (mid-December): with a month of value history, test whether our values or FantasyCalc's better predicted actual scoring where they disagree.

## Holding until the offseason (decided Nov 15)
1. Offseason rollover (early January, before offseason trades). After week 17 the site stays frozen on 2026: rest-of-2026 goes to zero and 2027 is not treated as the current season. Needs simulated January testing.
2. Trade partner matching by window (builds on the contention window)
3. Owner tendencies from Sleeper transaction history (who trades, overpays for picks, chases RBs)
4. Trade grades at trade-date values once snapshots cover past trades
5. Taxi squad advisor
6. Injury alerts (detection exists in the twice-daily refresh; needs a delivery channel)
7. 2027 rookie draft board: college model first, NFL draft capital after the late-April draft

## Ideas discussed, not started
- Player trajectory: "next year" number (2027 projected season vs 2026 pace). Bigger option: split long-range projections into "how good if he sticks" and "chance he sticks", after a backtest of young players' 3-5 year outcomes.
- Matchup column on the This week tab
