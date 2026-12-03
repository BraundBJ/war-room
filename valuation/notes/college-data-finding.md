# College production does not improve the rookie model — tested, twice

**Bottom line: raw final-season college production adds nothing once you know draft capital.
The null survives a data-quality challenge. No model change was made.**

## Data

Brady supplied two files:
- `NFL_Drafted_RB_WR_TE_2020_2025.xlsx` — 403 drafted RB/WR/TE, 2020–2025, final college season
- The 2026 class (70 players) pasted directly

Fields: Rush Att / Yds / TD, Rec / Yds / TD, Scrimmage Yds, Total TD. **No games played, no team
totals, no age at production, no career history.**

## Test 1 — does it add predictive value?

Leave-one-draft-class-out on 2020–2025 (393 players with both college production and NFL outcomes),
ridge and gradient boosting, pooled and per position.

| Features | Rookie-yr R² | Spearman |
|---|---|---|
| Draft capital + landing spot | **0.411** | **0.615** |
| + college production (15 features) | 0.385 | 0.591 |
| **College production alone** | **0.048** | **0.207** |

The 15-feature version was an unfair test on n=393, so it was rerun parsimoniously — one or two
well-chosen features at a time (scrimmage-yard percentile, receiving-yard percentile, receiving
share, touches percentile, yards per touch). **Every one moved R² by less than 0.01 in either
direction**, at every horizon (rookie year, year 2, year 3), pooled and per position.

Even the most theoretically motivated case failed: college receiving share for RBs in a full-PPR
league moved RB rookie-year R² from 0.355 to 0.344.

## Test 2 — is the null just measurement error?

Brady correctly noted many stats were derived rather than stated. Classical measurement error
attenuates toward zero, so this could have manufactured a false null. Split the historical file by
its own `Data Quality` flag:

| Subset | capital+landing | + college | college only | raw ρ(scrim %ile, rookie pts) | raw ρ(draft pick, rookie pts) |
|---|---|---|---|---|---|
| Derived (pbp recon), n=294 | 0.351 | 0.350 | 0.051 | WR +0.215 / RB +0.173 | WR +0.626 |
| **Stated (ESPN totals), n=99** | 0.447 | 0.443 | 0.089 | **WR +0.132** / RB +0.267 | **WR +0.750** |

The signal is **no stronger in the clean subset** — if anything weaker for WRs. In that same clean
subset draft pick alone correlates +0.750 against college production's +0.132, roughly 6×.
Measurement error is not the explanation. (Caveat: LOO on the stated subset only scored n=48 as some
classes were too small to fit; the raw correlations use the full n and agree.)

## Why

NFL teams already price college production into draft position. Draft capital is a summary statistic
of everything scouts know — production plus film, testing, medicals, interviews — so raw totals are
largely redundant with it.

## Data bug found in the historical file

**Receiving TDs are unusable.** 43% of play-by-play-reconstructed receivers with 700+ receiving yards
show ZERO receiving TDs — CeeDee Lamb 2019 (14 real), Garrett Wilson 2021 (12), Trey McBride 2021.
50.5% of all pbp-recon WR/TE rows have 0 rec TD vs 3.9% of ESPN rows. TDs were excluded entirely.
Receptions, yards and carries show no source bias within draft-round buckets and are sound.

## What would actually work

Breakout age, age-adjusted production, and team market share (dominator rating) — the metrics with
published predictive power. All three need what final-season raw totals cannot give: the player's age
at the time of production, his earlier seasons, and his team's totals as a denominator.

## Correction logged

An earlier claim that Jadarian Price (#21, small college workload behind Jeremiyah Love) was an
actionable model blind spot was **retracted** — it is the same class of signal that tested as null.
The Production-vs-Capital column remains in the workbook labeled as human judgment only.
