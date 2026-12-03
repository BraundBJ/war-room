# Which stats lead to fantasy points, in-season values, team value and the War Room page (Oct 29 2026)

**Design.** nflverse weekly stats, snap counts, play-by-play, injury reports and depth charts,
2012-2026, regular season, Sleeper-default full PPR. Each season split at week 7 to mirror 2026
(data through week 7). Code: `/home/claude/stats` (build_features.py, analyze_stats.py, feats.py,
score_2026.py, project.py, injury_returns.py, value.py, team_value.py, picks_value.py,
build_site_data.py). Pipeline order: build_features -> injury_returns -> project (about 11 min) ->
value -> team_value -> picks_value -> build_site_data -> /home/claude/site/add_picks-style edits on
page.src.html -> war_room.html -> publish.

## Which stats lead to points (2015-2025, weeks 1-7 -> PPG weeks 8+)

- **Opportunity leads, efficiency doesn't.** Stability (odd vs even weeks): snap share .93-.95,
  target share .89-.91, carry share .94. Efficiency near noise: YPC .11, RB catch rate .02.
- **Beyond points already scored** (partial r): target share best for WR (+.26) and TE (+.37); RB
  opportunities and carry share +.20; QB rushing +.16 to +.19, passing aDOT +.21.
- **TDs and efficiency regress** (partial r -.16 RB/WR, -.29 TE for TDs per game).
- OOS R2, PPG alone vs full: RB .583 -> .594, WR .586 -> .607, TE .524 -> .596, QB .248 -> .281.

## Projections (project.py)

Features: weeks 1-7 of t (games cut short by injury removed: snap share < half his norm, then missed
next game or on its injury report; 1,323 of 80,354 games), last three games (recent role), full t-1
and t-2, age, experience, draft pick, depth chart rank around week 7, weeks since last game, share of
the position's work held by absent teammates (and by teammates out 3+ games). Every drafted player is
included in his rookie and second seasons, stats or not. Per position x horizon (rest of 2026,
2027-2029): gradient-boosted PPG if healthy + P(healthy), season-held-out CV, recency weights,
calibration toward the mean by held-out slope. For the rest of 2026, a teammate with a season-ending
injury is treated as gone (18 players adjusted).
Calibrated OOS R2 (h0/h1/h2/h3): WR .64/.56/.47/.39, RB .61/.44/.34/.29, TE .59/.45/.32/.27,
QB .51/.17/.16/.11.

## Return timing (injury_returns.py)

2,507 absence spells since 2012 (listed Out/Doubtful, then missed games). Median games missed:
hamstring/ankle/concussion 2, knee/foot/back 3; ACL/Achilles = season over. IR = 4-game minimum.
Gives P(back by each week) for every injured player and an opportunity outlook (gaining / gaining at
risk / out / questionable). Rest-of-2026 healthy chance capped at P(back by week 14).

## Actual value (value.py)

Replacement (2025 healthy players, 12 lineups of 1QB/2RB/2WR/1TE/3FLEX): QB 17.9, RB 9.2, WR 9.7,
TE 9.7 PPG. **Value counts upside (Brady's request re rookies/breakouts):** season value =
P(healthy) x E[max(0, PPG - replacement)] x games, with PPG normal from the calibrated 10-90 band.
Contender weights 1.0/0.5/0.25/0.1, rebuilder 0.1/0.7/1.0/0.8.
**Display scale 0-10,000, linear**, league's most valuable player = 10,000 (scale factor 40.1 per
raw value point).

## Team value and trades (team_value.py, page)

Weekly lineup simulation per team, each simulated season drawing PPG from the player's range; value =
lineup points with minus without. Proportionality comes from lineup math. Teams: contenders BraundJB,
Squillifer, ryanswee, sstokes19, Karsty5, bigfoot95585374484; the rest rebuilders.
Trade score per side, -100 to +100, contender and rebuilder scales: net value / max(value sent, value
received). Overall = half the gap between the two teams' own-mode scores; within +-10 = fair.
Picks add their value directly (not through the lineup sim).

## Pick values (picks_value.py)

League rookie drafts: straight, 3 rounds; Sleeper tracks 2027-2029. Slot value = average realized
season value (max(0, PPG - replacement) x games, healthy seasons) of players taken at that slot in
straight 12-team 1QB rookie drafts, 2019-2023 classes, career years 1-3. Thin slots shrunk toward an
exponential curve (prior = 10 effective players; 1.01 rests on about 4), kept non-increasing. Without
shrinkage the 1.01-1.03 were inflated by Bijan/Gibbs/Breece. Season weights by draft year (2027 pick
counts 2027-2029; 2029 pick only 2029, so later picks read low). 2027 slots from a 20,000-run
standings simulation (points for + projected rest-of-season lineup, SD 90). On the 0-10,000 scale:
average 2027 1st ~1,100 contender / ~3,770 rebuilder; Harbaugh04's (~1.02) ~1,770 / ~6,010;
2028 1st ~420 / ~2,290. Brady's picks: 2027 2nd (from rkaufman25), 2028 1st/2nd, 2028 3rd (from
rkaufman25), 2029 1st/2nd/3rd; his own 2027 1st and 3rd were traded away.
Test trade: Brady's Taylor + 2028 1st for Harbaugh04's Bijan scores +28 for Brady, -7 for
Harbaugh04, overall +17.

## War Room page

Artifact "CTESPN Dynasty War Room" (claude.ai/artifact/4EqiekimDgWeVjmb4wD6HB), v3. Tabs: Team
(with your picks), Players, Trade (players and picks), League, Picks (capital by team, value by slot
with hit rates, every pick), Signals (role changes, usage vs scoring, free agents), How it works.
Player view: 2026 weekly points + usage share chart (injury games greyed), 2025 weekly, projections.
Snapshot through week 7; not auto-refreshing; perceived value not built.

## Known weakness

Ollie Gordon (MIA RB, starter since Achane's season-ending ACL): model gives 7.7 PPG rest of 2026;
historical lookalikes say 10.9 (TD-heavy, no targets) to 13.8 (50%+ carry share). Model is
conservative on mid-season role changes for low-pedigree players. To investigate.

## Brady's league

CTESPN Dynasty, league 1313707182407024640, Sleeper user BraundJB (roster 2), 5-2. Trade filter:
round trips within 21 days, FAAB-only, startup pick swaps; manual exclude Aug 30 McCarthy-for-Carson
Beck. Oct 10 Tyreek Hill for nothing unconfirmed. Data in `/home/claude/league/raw`.

## Next

Perceived value (crawl 1QB trades, fit trade-implied values), weekly refresh, Gordon-type
role-change fix, possibly extend the value window past 2029 for picks and young players.
