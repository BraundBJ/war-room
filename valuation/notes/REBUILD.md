# War Room: rebuild and refresh guide

Everything needed to rebuild the CTESPN Dynasty War Room page from scratch in a new session, from
public data only. Code is in this project under `claude/war-room/code/`, small saved data under
`claude/war-room/data/`. The workspace itself does not persist between sessions; this does.

Live page: https://claude.ai/artifact/4EqiekimDgWeVjmb4wD6HB (republish to this URL by passing it
as `url`; read it first with the Artifact tool's read action).
Rookie slot study dashboard: https://claude.ai/artifact/AQNBd2cfjJfYH4NCwMxu5i

## Live site (auto-updating)

GitHub repo **BraundBJ/war-room** (public), page at https://braundbj.github.io/war-room/ (Brady may rename
the repo to BJBDynasty; the URL then becomes braundbj.github.io/BJBDynasty/). `.github/workflows/weekly.yml`
runs every Tuesday 14:17 UTC, on any push to the pipeline/site/data, and from the Actions tab
("Run workflow", optional week). `run.sh` does the whole build: downloads (NFL history cached), detects
the last completed 2026 week from nflverse, runs every script in order, writes `public/index.html`,
deployed with GitHub Pages (source = GitHub Actions). `pipeline/wrconf.py` holds ROOT (env WR_ROOT) and
the week-derived constants (WEEK capped 4-16, REST = 17 - WEEK, LATE_MIN, BACK_BY). The repo is the
source of truth for code now; edit there and push. The Claude artifact page is the older manual copy.

Page architecture (v2, Oct 29): the page rebuilds every league-specific number in the browser from raw
Sleeper data (embedded snapshot `raw`, then a live refresh; any league via the League button or
`?league=<id>`): lineup slots incl. superflex, replacement (default league: weekly model; others: real
waiver wire, capped at starter level), player values (value.py formula in JS), team values (precomputed
`vals` for the default league while rosters match, else computed lazily at 800 sims), modes, season
simulator (6,000 runs of the real remaining schedule; finish/playoff odds; reverse standings = 2027 draft
order), pick values from per-slot curves (`slots` c27..r29), trades. Market values: FantasyCalc API
(format-aware, live in the browser; snapshot in `market`). Trends: last 3 full games vs earlier
(share +5 pts or snaps +10 pts). Every table sorts by clicking a header.

Nov 11 weekly model: weekly_data.py builds 2016-2026 player-weeks (features only from before each game:
season/last-3 form, usage shares, nflverse schedule lines -> implied team total and spread, opponent points
allowed to position vs league, home/dome/rest, injury report status + Friday practice, teammates out).
week_proj.py train (Tuesday full build) fits HistGradientBoosting, held-out corrections (Q + DNP x0.94, other
Q x0.98) and floor/ceiling ratios, saves proj/week_model.pkl + week_base.parquet + week_allow.parquet;
week_proj.py predict (full and light builds) writes proj/week_proj.json for WEEK+1 using fresh games.csv
lines and Sleeper statuses (play chance: Q 73%, full 91%, limited 74%, DNP 52%, D 2%). Backtest 2018-2025:
MAE 5.56 vs 5.79 best baseline, r .54 vs .50, start/sit rank .47 vs .42. Page: This week tab (my matchup
win chance from set/best lineups, start/sit swaps, best lineup, league matchups, every player). Sleeper
matchups now carry starters ([rid, mid, pts, starters]).

Nov 11: (1) injuries: value.py takes expected missed games off rest-of-season games (avail = mean P(back)
over remaining weeks; games0 *= avail / P(back by BACK_BY)), and Questionable uses Brady's study of 1,228
Questionable games 2016-2026: next game 73% play, x0.86 if he plays (hamstring 0.80, ankle 0.83, knee 0.85,
TE 0.79, cleared concussion 1.00). (2) Light refresh: MODE=light in run.sh, cron 13:37 and 22:37 UTC daily;
reuses the last full build's model (actions/cache key model-<run_id>, restored by prefix) and re-pulls Sleeper
injuries/rosters/schedule + FantasyCalc, then injury_returns -> value -> team_value -> picks -> site. Full rebuild
stays Tuesday 14:17 UTC. (3) Trade calculator Raw values mode: add any players/picks, sums on contender,
rebuilder and market scales, no lineup.
Compact view (Nov 4-6): cards with 6 key fields (tap for more), long lists boxed, odds/draft grids as strips.

Later Oct 29 additions: trade finder (Trade tab) proposes deals about even at FantasyCalc market value
(fairness: dead even ±3%, about even -5/+8%, overpay to +20%, lean my way) ranked by lineup gain in the
chosen goal, re-simulated with the calculator's model; up to 200 deals, gain-range filter. Overall and
position rank next to each player (viewing team's mode). First table column pinned; collapsible top bar.
Draft study: picks whose player never had an 8-game season count as misses (DNP tier); tier PPG lines;
median PPG per pick on chart hover (every game, never played = 0).
Calibration test (Oct 29): held-out forecasts by tier looked ~1 PPG low for top RBs 2-3 years out, but a
fitted calibration with a top-tier slope and a short-sample term (branch calibration-v2) moved
projections < 0.2 PPG, so it was not merged. Omar Cooper Jr. (2 full games after a week-1 injury) is a
small-sample edge case; offered a "small sample" tag, not built yet.

## Requirements

- Network egress on (Brady enabled all domains + api.sleeper.app) so Sleeper and GitHub load.
- `pip install --break-system-packages pyarrow scikit-learn scipy` (pandas, numpy present).
- League: CTESPN Dynasty, Sleeper league `1313707182407024640`, user `BraundJB` (roster 2).

## 1. Restore the layout (scripts use these absolute paths)

```
/home/claude/stats/            build_features.py feats.py analyze_stats.py score_2026.py project.py
                               injury_returns.py extend_horizons.py value.py team_value.py picks_value.py
                               build_site_data.py
/home/claude/stats/raw/        downloaded data (step 2)
/home/claude/stats/proj/       model outputs
/home/claude/stats/results/    stat-analysis outputs
/home/claude/site/page.src.html   page template (data goes in at __DATA__)
/home/claude/league/raw/       Sleeper league pulls (step 3)
/home/claude/rookie/raw/db_playerids.csv   Sleeper <-> gsis id map
/home/claude/rookie/results/by_slot.csv    rookie study hit rates  (= data/rookie_by_slot.csv)
/home/claude/war-room/slot_curves.json     saved pick slot curves  (= data/slot_curves.json)
/home/claude/rookie/results/site_study.json  Draft study tab data   (= data/site_study.json; static, historical)
```
Read each file with `project_read` and write it to its path (code files: `rookie_*` names go to
`/home/claude/rookie/scripts/` without the prefix; crawl_sleeper.py and export_picks.py are the
rookie crawl, only needed to redo the rookie study).

## 2. Public data (nflverse on GitHub, dynastyprocess id map)

```bash
cd /home/claude/stats/raw
B=https://github.com/nflverse/nflverse-data/releases/download
for y in $(seq 1999 2011); do curl -sSL -o week_$y.csv $B/stats_player/stats_player_week_$y.csv; done   # age cliffs only
for y in $(seq 2012 2026); do
  curl -sSL -o week_$y.csv   $B/stats_player/stats_player_week_$y.csv
  curl -sSL -o snaps_$y.csv  $B/snap_counts/snap_counts_$y.csv      # starts 2013
  curl -sSL -o pbp_$y.parquet $B/pbp/play_by_play_$y.parquet
  curl -sSL -o injuries_$y.csv $B/injuries/injuries_$y.csv
  curl -sSL -o depth_$y.csv  $B/depth_charts/depth_charts_$y.csv
done
curl -sSL -o players.csv $B/players/players.csv
mkdir -p /home/claude/rookie/raw && curl -sSL -o /home/claude/rookie/raw/db_playerids.csv \
  https://raw.githubusercontent.com/dynastyprocess/data/master/files/db_playerids.csv
```

## 3. League data (Sleeper)

```bash
cd /home/claude/league/raw; L=1313707182407024640; A=https://api.sleeper.app/v1
for p in league/$L league/$L/users league/$L/rosters league/$L/traded_picks league/$L/drafts state/nfl; do
  curl -sS -A war-room -o "$(echo $p | tr / _).json" "$A/$p"; done
curl -sS -A war-room -o players_nfl.json $A/players/nfl          # 14 MB, injuries + depth order
for w in $(seq 0 18); do curl -sS -A war-room -o tx_$w.json "$A/league/$L/transactions/$w"; done
```

## 4. Run order (from /home/claude/stats)

```bash
L=1313707182407024640; R=/home/claude/league/raw; IDS=/home/claude/rookie/raw/db_playerids.csv
python3 -I build_features.py raw features.parquet                      # ~20 s
python3 -I analyze_stats.py features.parquet results                   # which stats lead to points
python3 -I score_2026.py features.parquet $IDS $R/league_${L}_rosters.json $R/league_${L}_users.json results/scores_2026.csv
python3 -I injury_returns.py raw features.parquet $R/players_nfl.json $IDS proj/injury_outlook.json
python3 -I project.py features.parquet raw/players.csv proj            # ~11 min, run in background
python3 -I extend_horizons.py features.parquet raw/players.csv proj/projections_2026.csv   # 2030-2031 aging
python3 -I -W ignore age_cliffs.py raw proj/projections_2026.csv   # age cliffs + young-player floors (needs week_1999..2025)
python3 -I value.py proj/projections_2026.csv features.parquet $IDS $R/league_${L}_rosters.json $R/league_${L}_users.json proj/actual_values.csv
python3 -I team_value.py proj/actual_values.csv proj/actual_values_settings.json $R/league_${L}_rosters.json $R/league_${L}_users.json proj   # ~2 min
python3 -I picks_value.py proj/picks.json                              # uses saved slot curves if no crawl
python3 -I /home/claude/rookie/scripts/build_study_site.py /home/claude/rookie/data/rookie_picks.csv \
  /home/claude/rookie/outcomes.csv /home/claude/rookie/outcomes_seasons.csv /home/claude/rookie/results \
  /home/claude/rookie/results/site_study.json /home/claude/rookie/dash/ppg_trend.csv   # Draft study tab (or restore data/site_study.json)
python3 -I build_site_data.py /home/claude/site/data.json
python3 - <<'EOF'
s=open('/home/claude/site/page.src.html').read(); d=open('/home/claude/site/data.json').read().replace('</','<\\/')
open('/home/claude/site/war_room.html','w').write(s.replace('__DATA__', d))
EOF
```
The Draft study tab: SEM trend table from dash/ppg_trend.csv (rookie_ppg_trend.py) plus hit rates; no
steals/misses (Brady doesn't want them).
Then publish `/home/claude/site/war_room.html` with the Artifact tool, passing the page URL above.
Note: score_2026.py's last argument is its output; injury_returns must run before project.py
(project reads proj/injury_outlook.json for season-ending teammates) and value.py.

## 5. Weekly refresh: what to change

The pipeline is pinned to a week-7 vantage point. For a later week N:
- `build_features.py`: `EARLY_LAST = N` (the first-half / rest-of-season split, also the depth-chart
  snapshot date).
- `injury_returns.py`: `CUR_WEEK = N`.
- `build_site_data.py`: `"throughWeek": N`.
- `team_value.py` and the page's `WEEKS[0]` (rest of season length, currently 10): 17 - N.
- `value.py` rest-of-season healthy cap uses week 14 (needs 4+ games left); adjust once past week 13.
Re-pull steps 2 (2026 files only) and 3, then rerun step 4. The model retrains on history split at
the same week, so it stays matched to the vantage point.

## Design decisions (Brady's)

- Three numbers per player: perceived (market, not built yet), actual (statistical bet), value to a
  team (lineup simulation). Contender and rebuilder versions of each.
- Values proportional: lineup math, not a multiplier; one linear 0-10,000 scale, top player = 10,000.
- Contender vs rebuilder differ only by WHEN a player produces: both modes carry the same total season
  weight (normalized in value.py). Contender: rest of 2026 1.0, 2027 0.5, 2028 0.25, 2029 0.1 (before
  normalizing). Rebuilder: 0, 0.3, 0.8, 1.0, 1.0, 0.8 for 2026-2031. Old players (Henry, Kittle) must
  be worth more to contenders; young upside players rank higher for rebuilders.
- Age cliffs (Brady: older players need a real drop-off; young stars are valuable to both modes, more so
  to rebuilders): age_cliffs.py fits, from every fantasy-relevant season 1999-2025, P(8+ game season k
  years later) and the PPG change, by position, age and level, with retirements counted as misses. From
  the cliff age (RB 27, WR/TE 29, QB 32) healthy chance and PPG are pulled down to those rates when the
  model is higher. Young side: 2030-31 healthy chance follows the empirical curve from 2029, and pre-cliff
  PPG can't fall below last year's level times the empirical one-year change.
- Mode scales: build_site_data.py scales contender and rebuilder separately so the top 150 players sum to
  the same total in each (scaleC / scaleR in meta; the page's weigh() uses them).
- Aging: projection models split age at 27 (and experience at 6 seasons) with a monotone constraint,
  so past 27 projections can only hold or fall; 2030-2031 come from historical aging curves.
- Rookies and breakout candidates keep upside: value = E[max(0, PPG - replacement)].
- Games cut short by injury are excluded from averages (shown greyed on trend charts).
- Role changes, returning teammates and depth chart are modeled; opportunity outlook column with
  return timing.
- Trade scores -100 to +100 on contender and rebuilder scales, plus an overall winner and number.
- Picks valued on the same scale and usable in the trade calculator.
- Draft study tab: the rookie slot study on the page, sections in order: takeaways, slot by slot
  (tier mix, PPG with SEM, table with position mix and who went there), by position (compare matrix
  across 8 slot ranges plus a per-position view), seat, steals and misses, checks. page.src.html
  already contains it (study.js / study.css / add_study_tab.py were the one-time patch).
- Fake trades excluded: round trips within 21 days, FAAB-only, startup pick swaps, and the Aug 30
  J.J. McCarthy for Carson Beck trade (data/trade_excludes.json). Oct 10 Tyreek Hill for nothing:
  unconfirmed.

## Open items

- Perceived value: crawl 1QB dynasty trades and fit trade-implied values.
- Ollie Gordon-type role changes: model gives 7.7 PPG rest of 2026 vs historical lookalikes 10.9-13.8.
- Elite old TEs keep more value than RBs (Kittle rebuilder #49) because history says elite TEs play long.
- Scheduled weekly refresh not set up.
