# War Room research materials

Assembled 2026-12-03 for independent validation. This branch is an orphan branch: it shares no history
with `main`, contains no workflow files, and nothing here is built or deployed. `main` and the live site
were not touched.

Every file here is an original: copied byte for byte from `main` (commit 7f75469), from the `history`
branch (commit 0df0382), from other repo branches, or from the Claude Project docs where the rookie
study scripts and research notes were saved. Nothing was regenerated or rewritten. `MANIFEST.sha256`
lists a checksum for every file, and the "Provenance" table below says where each file came from.

## The most important limitation: the raw rookie data is gone

The rookie study's raw datasets were never committed to GitHub or saved to the Project. They lived only
in the temporary cloud workspace of the session that ran the crawl on 2026-10-29 (`/home/claude/rookie`),
and that workspace has since been reclaimed. I checked this session's workspace, every branch of the
repo, the Project docs and Google Drive. None of them has the files. I can't provide:

| File | What it was |
|---|---|
| `sleeper_rookie.db` | SQLite output of `crawl_sleeper.py`: users, leagues, drafts, picks |
| `data/rookie_picks.csv` | `export_picks.py` output: 209,599 round 1-3 picks from 5,871 drafts in qualifying leagues |
| `outcomes.csv`, `outcomes_seasons.csv` | `rookie_build_outcomes.py` output: per-player tiers and per-player-season stats |
| `results/*.csv` other than `by_slot.csv` | `rookie_analyze.py` outputs: by_round, by_round_position, value_curve, by_seat, who_goes_where, player_surplus, era_split, snake_by_round, class2024_by_round, year1_signal, coverage.json |
| `dash/ppg_trend.csv` | `rookie_ppg_trend.py` output |

What does survive:

- **`rookie_study/results/rookie_by_slot.csv`** is the original `results/by_slot.csv`: per-slot picks,
  distinct players, effective players, tier shares, hit rate with bootstrap interval, VOR mean with
  interval and median.
- **`rookie_study/results/site_study.json`** is the original output of `rookie_build_study_site.py`.
  It embeds most of the lost result tables verbatim: `coverage` (= coverage.json), `rounds`
  (= by_round.csv), `seats` (= by_seat.csv), `era` (= era_split.csv), `snake` (= snake_by_round.csv),
  `c2024` (= class2024_by_round.csv), `y1` (= year1_signal.csv), `trend` (= ppg_trend.csv), `surplus`
  (= player_surplus.csv, selected columns), plus slot-range and position blocks with bootstrap
  intervals. It does not contain pick-level or player-level rows.
- **`rookie_study/results/slot_curves.json`** is the saved pick-value curve that `picks_value.py` uses
  when the crawl data is absent (which is now always).

**Outcomes can be rebuilt; the pick sample can't.** `rookie_build_outcomes.py` is deterministic given
nflverse weekly stats for 2017-2025 and the dynastyprocess id map. A rerun should match the original
closely, apart from any later stat corrections or id map edits. The pick sample can't be rebuilt
exactly. The crawl was a snowball through connected Sleeper users, stopped by a 2-hour time cap, and
the seed it started from isn't recorded. A fresh crawl would produce a different set of leagues. You
asked for originals only, so I did not run either.

## What's here

```
rookie_study/
  scripts/   crawl_sleeper.py, export_picks.py, rookie_build_outcomes.py, rookie_analyze.py,
             rookie_ppg_trend.py, rookie_build_study_site.py      (Project doc copies, 2026-10-29)
  results/   rookie_by_slot.csv, site_study.json, slot_curves.json (repo main, data/)
  notes/     rookie-slot-study.md   design decisions and results as written on 2026-10-29
valuation/
  pipeline/  every script in main's pipeline/ (projections, aging, injuries, values, team values,
             picks, weekly model and backtest, playoff projections, projection tracker, snapshots)
  site/      page.src.html: the in-browser half of the model (lineup simulation, team values, season
             simulator, trade scoring, pick values from curves, playoff seeding)
  build/     run.sh (exact build order), assemble.py, requirements.txt, repo README,
             weekly.yml.txt (the GitHub Actions workflow, renamed so it can't run here),
             trade_excludes.json
  notes/     stat-signal-finding.md, REBUILD.md, ROADMAP.md, dynasty-model-v3-handoff.md,
             college-data-finding.md
experiments/ calibration-v2.patch + commit line: the tested, unmerged projection calibration
projection_tracking/  history branch track/: weekly projections (weeks 1-10 backtest, 11-13 live),
             Sleeper actual points and Sleeper's projections per week
value_history/  history branch values/: daily contender, rebuilder and market values since Nov 15
git_history.txt  full commit log of main, history and every experiment branch
MANIFEST.sha256
```

## How the rookie study works (scripts in run order)

1. **`crawl_sleeper.py`** (stdlib only). It snowballs Sleeper users, listing each user's leagues for
   2024, 2022 and 2019, and walks `previous_league_id` back to 2017. A league qualifies if it is
   dynasty (`settings.type == 2`), has 12 rosters, `rec == 1`, `bonus_rec_te == 0`, exactly one QB slot
   and no SUPER_FLEX. For qualifying league-seasons 2017-2024 it stores drafts with 8 rounds or fewer,
   or `player_type == 1`, plus every pick. The rate limit was 600 calls a minute, and the run stopped
   at a 2-hour cap with 5,997 drafts stored.
2. **`export_picks.py`** exports completed drafts in qualifying leagues, rounds 1-3. Columns: draft_id,
   league_id, season, type (linear/snake), rounds, teams, player_type, pick_no, round, draft_slot,
   player_id, position, years_exp, picked_by.
3. **`rookie_build_outcomes.py`** scores Sleeper-default full PPR from nflverse weekly stats (INT -1,
   fumbles lost -2, 2-pt +2), regular season only.
   - **Qualifying season:** 8+ games.
   - **Positional rank:** PPG rank among qualifiers.
   - **Tier:** the best qualifying season in the window.
     - Star: RB/WR top 12, QB/TE top 6
     - Hit: 13-24 / 7-12
     - Solid: 25-36 / 13-18
     - Miss: 37-48 / 19-24
     - Bust: below Miss
     - No qualifying season: becomes DNP downstream
   - **Window:** 3 seasons for the 2017-2023 classes, 2 for the 2024 class.
   - **VOR per qualifying season:** max(0, PPG - replacement) x 17. Replacement is that season's QB13,
     RB37, WR49 and TE13 by PPG.
   - **Id mapping:** dynastyprocess `db_playerids.csv` (Sleeper id to gsis id, plus draft year).
4. **`rookie_analyze.py`** applies the filters:
   - 12 teams, seasons 2017-2024, rounds 1-3.
   - A draft counts as a rookie draft if 80% or more of its picks are that year's rookies.
   - Non-rookie picks inside rookie drafts are dropped.
   - Pick-in-round = pick_no - (round - 1) x 12.
   - Position is Sleeper's at draft time.

   Then the estimates:
   - **Hit rate:** Star + Hit, with DNP in the denominator.
   - **Headline:** linear drafts, 2017-2023 classes.
   - **Intervals:** cluster bootstrap over distinct players. One multinomial draw of player weights
     (B = 2000, seed 2026) is reused across every table. Each player's picks are weighted by their
     count, and intervals are 2.5-97.5 percentiles.
   - **Effective players:** (sum of picks per player)^2 / sum of (picks per player)^2.
   - **Value curve:** weighted isotonic regression (PAVA, non-increasing, weights = effective players)
     on VOR and on hit rate.
   - **Robustness checks:** an era split (2017-2019 vs 2020-2023), snake drafts, and the 2024 class on
     2 years.
   - **Year-1 PPG signal:** predicts a years 2-3 starter season, so year 1 never grades itself.
5. **`rookie_ppg_trend.py`** produces PPG by career year (healthy seasons only) and a within-player OLS
   slope for players with 2+ healthy seasons. SEM = SD of a player-cluster bootstrap (B = 2000, seed 31).
   RB/WR/TE only.
6. **`rookie_build_study_site.py`** produces the site's tables, with slot ranges by position. It uses
   the same bootstrap (B = 1500, seed 2026) and adds median PPG per pick over every game played, with
   never-played = 0.

Note: the scripts call each other by their workspace names (`analyze.py`, `build_outcomes.py`,
`ppg_trend.py`, `build_study_site.py`). The `rookie_` prefix was added when they were saved to the
Project.

## How the rookie pick values work (`valuation/pipeline/picks_value.py`)

- **Slot value:** the mean realized season value, max(0, PPG - replacement) x games over healthy
  seasons, of players taken at that slot. It uses straight 12-team 1QB rookie drafts, 2019-2023
  classes, career years 1-3, with the site's flex-aware replacement.
- **Shrinkage:** thin slots are shrunk toward a fitted exponential curve (prior = 10 effective
  players), and the curve is kept non-increasing.
- **Career years 4-5:** hold the year-3 level, 5% off in year 5.
- **Season weights:** the same contender and rebuilder weights as players, through 2031. A 2027 pick
  counts 2027-2031, a 2029 pick only 2029-2031.
- **2027 draft slots:** come from a simulated finish (points for plus projected rest-of-season lineup,
  with noise). 2028-2029 picks average over all 12 slots. The page redoes this in the browser with its
  season simulator.

With no crawl present, the script loads the saved `slot_curves.json`, and that's the live path.

## How the player values work (in run order; see `valuation/build/run.sh`)

1. **`build_features.py`:** player-season features from nflverse 2012-2026. Games cut short by injury
   are removed when snap share falls below half his norm and he then missed the next game or was on
   its injury report.
2. **`injury_returns.py`:** 2,507 absence spells since 2012 give P(back by week) for each injured
   player. Questionable multipliers come from a study of 1,228 Questionable games.
3. **`project.py`:** per position and horizon (rest of 2026, then 2027-2029), gradient-boosted PPG if
   healthy plus P(healthy).
   - Validation: season-held-out cross-validation, recency weights, then calibration toward the mean
     by the held-out slope.
   - The age split at 27 and the experience split at 6 seasons carry a monotone constraint.
   - Calibrated out-of-sample R² for h0/h1/h2/h3:
     - WR .64/.56/.47/.39
     - RB .61/.44/.34/.29
     - TE .59/.45/.32/.27
     - QB .51/.17/.16/.11
4. **`extend_horizons.py`:** 2030-2031 from historical aging curves.
5. **`age_cliffs.py`:** empirical P(8+ game season k years later) and PPG change by position, age and
   level, from 1999-2025, with retirements counted as misses.
   - From the cliff age (RB 27, WR/TE 29, QB 32), the model is pulled down to these rates.
   - Young players get floors so healthy chance can't fall faster year to year than the empirical
     curve (added Nov 15).
6. **`value.py`:**
   - Season value = P(healthy) x E[max(0, PPG - replacement)] x games, with PPG treated as normal from
     the calibrated 10-90 band.
   - Contender and rebuilder are differently weighted sums over seasons. The weights are design
     choices, not fitted.
   - Display scale 0-10,000. Contender and rebuilder are scaled separately (top 150 players sum to the
     same total).
7. **`team_value.py`:** weekly lineup simulation. A player's value to a team = lineup points with him
   minus without him.
8. **`weekly_data.py`, `week_proj.py`, `weekly_backtest.py`:** the week-ahead model (HistGradientBoosting
   on 2016-2026 player-weeks, pre-game features only). The leave-one-season-out backtest for 2018-2025
   recorded MAE 5.56 vs 5.79 for the best baseline (REBUILD.md). The backtest's output tables were not
   saved, only those summary numbers.
9. **`proj_track.py`:** live accuracy tracking. See projection_tracking/ and the limitations below.

## Experiments and decisions about what to keep

- **Kept:**
  - DNP picks counted as misses (survivor bias otherwise)
  - absolute tiers rather than slot-relative grading
  - player-clustered intervals rather than picks treated as independent
  - age cliffs
  - the young-player healthy floor
  - injury-aware rest-of-season games
  - Questionable multipliers
  - availability calibration for playoff weeks
- **Tested, not merged:** projection calibration v2 (`experiments/calibration-v2.patch`). It added a
  top-tier slope and a short-sample term, and moved projections by less than 0.2 PPG.
- **Tested, null:** college production adds nothing once draft capital is known (college-data-finding.md).
- **Rejected:** dropping the last_pts learner, monotone constraints on availability, seed averaging, a
  restricted games-model feature set, and analyst rankings as an input. These are in
  dynasty-model-v3-handoff.md, which covers the August workbook model that preceded this pipeline.
- **Considered, not built:** blending week projections with Sleeper's, a trajectory metric, QB
  multi-horizon shrinkage, and split "if he sticks" / "chance he sticks" projections (ROADMAP.md).
- Every code change since 2026-10-29, with its reason, is in `git_history.txt`.

## Known limitations, exclusions and statistical issues

**Rookie study**

1. **Not a random sample.** Leagues come from a snowball through connected users from one unrecorded
   seed. They may over-represent engaged, long-running leagues.
2. **Effective coverage is 2019-2023.** Sleeper has almost no straight rookie drafts before 2019. The
   headline sample is 3,000 drafts in 2,991 leagues: 104,470 picks of only 434 distinct players.
3. **The binding sample size is players, not picks.** Thousands of leagues drafting the same rookie are
   one outcome. 1.01 rests on about 4 effective players (4.3 in rookie_by_slot.csv), so its 98.6% hit
   rate is really "5 for 5." More leagues won't narrow the intervals much.
4. **Clustering is by player only.** Within-league and within-draft dependence (the same managers, the
   same class) is not modeled.
5. **The league filter uses each league-season's settings.** Leagues that changed format between
   seasons are judged per season.
6. **Rookie-draft detection is heuristic.** It needs 8 rounds or fewer (or a rookies-only draft) and
   80%+ rookie picks. 634 drafts were dropped as non-rookie drafts, and 5,241 non-rookie picks were
   removed. Pick-in-round assumes exactly 12 teams.
7. **Tiers use the best qualifying season in the window.** That's more optimistic than an average. Rank
   is among 8+ game qualifiers, so availability shows up only through DNP and through missing seasons.
8. **Two different replacement levels.** The study's VOR uses fixed ranks (QB13/RB37/WR49/TE13). The
   site's pick values use the league's flex-aware replacement (3 FLEX), so the two VOR scales aren't
   identical.
9. **The 2024 class has a 2-year window, and 2025 is excluded.**
10. **PPG tables cover healthy seasons only.** They describe production when playing. The hit rates
    carry the availability risk.
11. **Year-1 signal groups are small.**

**Valuation**

12. **Forecast skill falls steeply with horizon,** especially QB (R² about .1-.2 beyond this season).
    Long-range values lean on aging curves and shrinkage more than on player-specific signal.
13. **Long-range expected-value projections slope down for nearly every young player.** That's
    uncertainty, not aging. The young-player floor addresses healthy chance only, not PPG.
14. **Several parameters are design choices, not estimates:**
    - contender and rebuilder season weights
    - the 0-10,000 scaling (top-150 sums equalized)
    - the trade fairness bands
    - the cliff ages
15. **Replacement levels come from one season** (2025 healthy players in the league's lineup).
16. **Market values (FantasyCalc) are shown next to the model but never enter it.**
17. **Fake or partial trades are excluded from trade history:** round trips within 21 days, FAAB-only
    deals, startup pick swaps, and one manual exclusion (trade_excludes.json).
18. **Current `main` has a trade guardrail that's on by default for Brady's roster.** Commit 7f75469,
    "Add optional personal conservative trade guardrail," authored by BraundBJ. For trades involving
    BraundJB in the default league, it subtracts 10% of the larger side's value from his side's net, or
    adds it to the other side's net when he is the partner. It applies in trade scoring and in the trade
    finder. It does not change player or team values. A checkbox on How it works turns
    it off. Earlier that night a similar "trade handicap" was added and reverted (see git_history.txt).

**Weekly projections and tracking**

19. **The 2026 weeks 1-10 tracking rows are a backtest,** from a model trained on 2016-2025 only.
    - It used the final weekly injury report, which a live projection might not have had.
    - Across those weeks our mean absolute miss was 5.48 vs Sleeper's 5.35. We were closer on 47% of
      players, and players outscored our projection by about 0.7 points on average.
20. **Weeks 11-13 are live:** each player's last projection saved before kickoff. The saves run twice
    daily, so late inactives aren't reflected.
21. **Sleeper's own projections were fetched after the games.** I assume they are Sleeper's final
    pre-game numbers but can't verify that.
22. **The scored set:** players who played, with ours or Sleeper's projection at 5 points or more, and
    both projections must exist.

**Data provenance gaps**

23. **Model intermediates aren't in the repo.** These are projections_2026.csv, features.parquet,
    week_model.pkl and actual_values.csv. Each Tuesday build regenerates them and keeps them only in the
    GitHub Actions cache, which can't be downloaded directly. Getting them would mean running a workflow
    that uploads them as an artifact. I didn't do that, because you asked for no runs or deploys.
24. **The August workbook model is not in the repo.** That's the predecessor model in
    dynasty-model-v3-handoff.md. Its pipeline lived in a temporary workspace too. Its output workbooks
    are in Google Drive ("2026_Dynasty_Statistical_Startup_Model_v3_0/v3_4" and
    "2026_Dynasty_Draft_Board_SIMPLE").
25. **Project-doc copies of the valuation scripts (claude/war-room/code/) are Oct 29 snapshots.** The
    versions here are from `main`, which supersedes them. Every intermediate version is in the repo's
    git history from 2026-10-29 on.

## Provenance

| Path here | Source |
|---|---|
| rookie_study/scripts/*.py | Claude Project docs `claude/war-room/code/` (saved 2026-10-29 from `/home/claude/rookie/scripts`) |
| rookie_study/notes/rookie-slot-study.md | Project doc `claude/rookie-slot-study.md` (2026-10-29) |
| rookie_study/results/* | repo `main` `data/` at 7f75469 |
| valuation/pipeline/*, site/, build/ | repo `main` at 7f75469 (`.github/workflows/weekly.yml` renamed to `weekly.yml.txt`) |
| valuation/notes/* | Project docs (`claude/stat-signal-finding.md`, `claude/war-room/REBUILD.md`, `claude/war-room/ROADMAP.md`, `claude/dynasty-model-v3-handoff.md`, `claude/college-data-finding.md`) |
| experiments/calibration-v2.patch | `git diff main...calibration-v2 -- pipeline` |
| projection_tracking/, value_history/ | repo `history` branch at 0df0382 |
| git_history.txt | `git log` of every remote branch |
