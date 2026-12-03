# Rookie draft slot study: design, results, status

**Question:** how often does each rookie draft slot (1.01 to 3.12) return a starter-level player in
12-team dynasty, 1QB, full PPR, no TE premium, straight (linear) drafts?

## Decisions (Oct 29 2026)

- **Data:** Sleeper public API. Brady enabled network egress (all domains + api.sleeper.app), so the
  crawl ran in Claude's workspace. Stdlib-only `crawl_sleeper.py` snowballs users (league lists for
  2024, 2022, 2019), walks `previous_league_id` chains back to 2017, stores short drafts (<= 8 rounds
  or rookies-only) and picks in SQLite. Resumable. Background runs cap at 2 hours.
- **Outcomes:** nflverse weekly stats 2017-2025, Sleeper-default PPR (INT -1). A season counts only
  with 8+ REG games; positional rank by PPG among qualifiers.
- **Tiers, absolute (same bar at every slot), best qualifying season in window:**
  Star RB/WR top 12, QB/TE top 6 | Hit 13-24 / 7-12 | Solid 25-36 / 13-18 | Miss 37-48 / 19-24 | Bust below.
  Hit rate = Star + Hit. Players who never had a qualifying season count as a sixth outcome,
  "never 8 games" (DNP), inside the denominator as misses (Brady, Oct 29: excluding them was survivor
  bias). Their VOR is 0. Pick value curves already counted them as 0.
- **Tier PPG lines** (average 2017-2025): Star RB 15.2+, WR 15.9+, QB 20.7+, TE 12.2+ | Hit RB 12.2,
  WR 13.6, QB 18.3, TE 9.8 | Solid RB 9.7, WR 11.8, QB 16.5, TE 8.4 | Miss RB 7.5, WR 10.2, QB 14.8, TE 7.2.
- **VOR:** per qualifying season, max(0, PPG - replacement) x 17; replacement QB13/RB37/WR49/TE13.
- **Window:** 3 years. 2024 class shown separately on 2 years. 2025 out.
- **Position** for splits = Sleeper pick metadata (position at draft time), not current position.
- **Inference:** cluster bootstrap over distinct players.
- **Year-1 signal** predicts years 2-3 only, so year 1 never grades itself.
- **Rejected from the DynastyGPT Reddit post:** slot-relative grading, market value inside the
  grade, counting picks as independent. Slot-relative idea kept as a separate surplus view.

## Results (Oct 29 2026, never-8-games picks counted as misses)

Crawl stopped at the 2-hour cap: 5,997 drafts stored; 5,230 rookie drafts used (4,457 straight,
770 snake), 5,208 leagues, 182k picks, 607 distinct rookies. Sleeper has almost no straight rookie
drafts before 2019, so the headline is effectively the **2019-2023 classes**.

- Round hit rates (straight): R1 59.8% (95% 46.0-72.7), R2 27.6%, R3 15.0%. With never-8-games picks
  excluded they were 61.7 / 29.5 / 19.5; round 3 had the most survivor bias (23% of picks never got
  an 8-game season). Snake nearly identical (61.8 / 28.4 / 14.3).
- Value cliff after 1.03: VOR/season 1.01 116.7, 1.02 101.8, 1.03 71.4, 1.04 46.9. Late first
  (1.10, 26.6) barely beats early second (2.03, 19.7).
- 1.01 is only ~4 effective players (Jacobs, CEH, Najee, Breece, Bijan): read it as 5 for 5, not a
  precise 98.6%.
- Straight-draft seats: seat 1 expected VOR 149 vs seat 12 45; seats 9-12 roughly flat.
- 1QB lesson: R1 QBs and TEs return almost nothing over replacement even when they "hit".
- By position: early firsts favor RBs (stars 89% at 1.01-1.03), mid firsts favor WRs on hit rate,
  late firsts RB 40% vs WR 22%, round 2 TEs hit most often (thin sample).
- Year-1 PPG: RBs at 14+ PPG and WRs at 11+ PPG as rookies hit later far more often; small groups.
- PPG tables (3-year PPG with SEM, trend per year) use healthy seasons only, so they describe what
  players produce when they play; the hit rates carry the availability risk.

Results live on the Draft study tab of the War Room site (https://braundbj.github.io/war-room/).
The older "Rookie Draft Slot Study" Dashboard artifact predates the never-8-games change.
Data/scripts in `/home/claude/rookie` (results/, dash/); code copies in claude/war-room/code/.

## Status / next

More leagues will not tighten intervals much (bottleneck is distinct players). Options: crawl more
for 2019 coverage.
