# Dynasty Draft Model v3.5 — build notes and handoff

12-team dynasty, 1QB, full PPR, no TE premium. 1QB/2RB/2WR/1TE/**3FLEX**/K/DST, 6–7 bench, 3 taxi, 3 IR.
Snake with 3rd-round reversal, picking 10th: 1.10 → 2.03 → 3.03 → 4.10 → 5.03 → 6.10 → 7.03 → 8.10
→ 9.03 → 10.10 → 11.03 → 12.10 (overall 10, 15, 27, 46, 51, 70, 75, 94, 99, 118, 123, 142).
Draft Aug 22 2026.

## Bugs found in the GPT-built v2.1 workbook

1. **Season totals, not per-game rates.** corr(2025 games played, model-vs-market gap) = **0.73**.
2. **`target_share` was also a season-total ratio.** Nabers 0.271 true vs 0.070 as the model saw it.
3. **"Future" was Win Now × a constant.** corr(Win Now, Future) = 0.984.
4. **Reliability calibration wrong in form.** `R²·Raw + (1−R²)·WinNow` shrinks toward a *different quantity*,
   not the mean; model output is already shrunk. Double-shrinks, biases toward proven veterans.
5. **Scores were rank percentiles**, destroying cardinal spacing.
6. **Replacement not flex-aware.** McBride 8th by true 2025 VOR; v2.1 had him 41st.

## Bugs found in my own rebuild

- **Re-solving replacement per future year** — it decayed (RB 129→51 by 2029), inflating future VOR for
  whoever holds value longest. Fixed: hold 2026's levels constant.
- **NNLS stack weights normalised to sum to 1** — breaks the fit. Fixed: NNLS with intercept, no normalising.
- **2026 draft class carries ESB ids, not GSIS ids** — every rookie silently dropped until remapped.
- **Rookie uncertainty bands as unconditional ratios** — 495-point ceiling for Love. Fixed: binned by
  prediction level.
- **Convexity premium as the headline number** — adds ~8–11% for veterans, 23–49% for rookies. Now a
  separate Upside column; default is the plain point estimate.
- **ROOKIE TRAINING SET POISONED (v3.4).** nflverse `draft_picks` goes back to 1936, and absence is scored
  as zero points, so every pre-1999 draftee had all four career-year outcomes recorded as 0. ~40% of the
  rookie sample were phantom busts. Tell: top-10 drafted RBs showed a median rookie season of **0.0 points**
  and a 62% bust rate. Fixed by restricting to 2000+ drafts and bounding outcome years to the panel.
  Clean base rates, top-10 RB picks: **208 / 183 / 232 / 184** across career years 1–4, 6% year-one bust.
- **Conditional formatting stripped by the LibreOffice recalc pass.** Colours kept vanishing. Fixed by
  writing every fill as a static `PatternFill` computed in Python.
- **Sim v1: noise floor swamped the sigma sweep.** `sd = max(2.5, mult·ADP)` meant the floor bound for every
  ADP under ~18, so the three "chaos levels" produced identical round-1 results. Floor is now swept with the
  multiplier.
- **Sim v1: survival contaminated by my own picks.** Love showed 99% available at 1.10 and 0% at 2.03 —
  because the greedy policy *took him at 1.10 every time*. Survival is now measured with Brady modelled as a
  neutral ADP drafter, so "still there" means "no opponent took him".
- **Sim v1: live pool ran dry.** Opponents only considered ADP ≤ 189 while the draft runs 144 picks, so late
  rounds were near-deterministic by exhaustion rather than by market behaviour. Pool widened to 284.

## Sleeper ADP (v3.5) — market data, kept strictly outside the model

199 of the top 200 Sleeper ADP slots captured from screenshots (rank 194 missing), 186 skill-position.
**183 of 186 joined to the board** by first-initial + last name + position + team, three-stage fallback.

Three ADP players have no model projection, and the reasons are structural, not scoring failures:

- **Travis Hunter** (ADP 109) — on the 2026 roster file as WR/JAX, but nflverse recorded his 2025 rookie
  season at DB, so the QB/RB/WR/TE panel filter dropped it. A 2025 draftee with no offensive history and not
  in the 2026 rookie cohort falls through both doors.
- **Stefon Diggs** (151) and **Deebo Samuel** (158) — full 2025 stat histories, but absent from the nflverse
  2026 roster snapshot, and `value.py` inner-joins on that roster. They signed after the snapshot.

Coverage audit: 907 skill players on 2026 rosters, **709 scored**. Of the 198 missing, only 6 had 2025 PPR
above 40, all backup QBs with ≤5 games (incl. **Kyler Murray, MIN** — relevant to Jefferson but marginal as
a 1QB asset). Not worth re-running the value chain the day before the draft.

### What the ADP join revealed

**The "reaches" are an availability story, not a talent disagreement.** Nearly every player Sleeper rates far
above the model is flagged Low confidence and missed 2025 games. Health-neutral rank closes most of the gap:

| Player | Model rank | Health-neutral | Sleeper ADP rank | 2025 games |
|---|---|---|---|---|
| Jonathon Brooks | 565 | **102** | 111 | 3 |
| Braelon Allen | 322 | **110** | 154 | 4 |
| Mike Evans | 236 | **76** | 94 | 8 |
| Terry McLaurin | 193 | **105** | 78 | 10 |
| Isiah Pacheco | 470 | 210 | 165 | 13 |

The 40 biggest "reaches" have a median of 12 games played in 2025 vs 16 for the ADP field as a whole. This
validates the Health-Neutral column rather than requiring a model change.

**The "values" are mostly QB and TE**, which is what flex-aware VOR should produce in a 1QB league — the
model prices one good year at full value while a dynasty market discounts age hard. Stafford's 57.2 overall
is 43.8 win-now and 13.4 future; that is an honest disagreement about paying for win-now, not a bug.

### Open question flagged, not acted on

Multi-year QB projections look directionally wrong for old QBs — Stafford projects **18.7 ppg in 2029 at age
41** vs 15.9 in 2026, and Dak projects up from 33 to 37. Consistent with the known finding that QB PPG has
negative OOS R² at h=2/h=3, meaning those horizons are mean-reverting noise. A principled fix is to shrink
each horizon toward the position mean by its measured OOS R², which at R² ≤ 0 collapses QB future value to a
constant. **Not applied** — it is a real methodology change and the day before a draft is the wrong time.
It mostly affects QBs ranked 50–80 overall, well outside the picks that matter.

## Draft simulation (new in v3.5)

`sim.py` — 12 teams, 3rd-round reversal, seat 10, 12 rounds. Opponents score every available player as
ADP + N(0, sd) and take the minimum, with a soft roster-need cap. **sd is swept, not fitted**: tight
(max 1.5, 0.10·ADP), typical (2.5, 0.14), chaotic (4.0, 0.20). Published survival numbers average all three.
Pick sequence asserted against Brady's stated picks at import.

### Survival to 1.10 / 2.03 (typical)

| Player | Model # | ADP | at 1.10 | at 2.03 |
|---|---|---|---|---|
| Josh Allen | 10 | 8.8 | 25% | 0% |
| Justin Jefferson | 35 | 9.9 | 48% | 1% |
| Malik Nabers | 70 | 10.6 | 65% | 1% |
| CeeDee Lamb | 8 | 11.4 | 78% | 3% |
| Jonathan Taylor | 17 | 13.0 | 94% | 18% |
| **De'Von Achane** | 6 | 13.3 | **95%** | **23%** |
| **Jeremiyah Love** | 2 | 15.6 | **100%** | **73%** |
| Omarion Hampton | 34 | 16.6 | 100% | 86% |

**This corrects the earlier hand-computed advice.** I had told Brady to take Love at 1.10 based on a 66%
break-even and his mocks showing ~50% Achane survival. With real ADP the picture flips: Love falls to 2.03
about three-quarters of the time, Achane almost never does.

### First-pick branch comparison (force X at 1.10, then greedy on model value for picks 2–12)

Paired seeds, 3000 sims per regime:

| Draft chaos | Achane haul | Love haul | Difference | ±95% | Verdict |
|---|---|---|---|---|---|
| tight | 1841 | 1795 | **+45.8** | 3.7 | Achane |
| typical | 1830 | 1813 | **+17.7** | 4.1 | Achane, barely |
| chaotic | 1854 | 1856 | −2.3 | 4.1 | coin flip |

Taking Achane ends with **both** Achane and Love 76% of the time; taking Love ends with both only 42%.
But the total-haul edge is ~1% and evaporates as the draft gets chaotic. **Live rule: if picks 1–9 have
tracked ADP closely, take Achane; if the draft has been wild, take either.**

The far larger errors are at the bottom of that table — Nabers at 1.10 costs −192 and Bowers −268 vs the
best branch. Jefferson costs −107, confirming he is a trap at 1.10 by the model's reckoning.

## Availability vs talent (the key structural finding)

- If games played were known perfectly, R² goes 0.50 → 0.79 (QB 0.42 → 0.87). **55–80% of all model
  error is availability, not talent.**
- Replacing the games forecast with a flat constant changes R² by ~0.006, and for QB the constant is
  *better*. Availability matters enormously and is close to unforecastable.
- Ranking on rate instead of totals is better by 3–6 Spearman points for RB/WR/TE.
- QB oddity: among QBs with 8+ games, next-season PPG has R² 0.089 at h=1 and **negative** at h=2/h=3.
- Hence the **Health-Neutral Rank** and **Availability Cost** columns.

## Historical validation (clean data, cohorts 2000–2019, realized 7-yr discounted VOR)

| Asset class | n | mean | median |
|---|---|---|---|
| ROOKIE RB, picks 1–10 | 16 | **353** | 271 |
| Established RB, 250+ pts, age ≤26 | 73 | 334 | **323** |
| Established WR, 250+ pts, age ≤26 | 73 | 307 | 292 |
| Established WR, 250+ pts, age 27–29 | 66 | 272 | 279 |
| ROOKIE RB, picks 11–32 | 32 | 164 | 117 |
| ROOKIE WR, picks 1–10 | 28 | **152** | 77 |

Top-10 rookie RBs are the best asset class by mean but *not* by median — a fat right tail, not reliability.

## v3.2 features added at Brady's suggestion (both validated)

- **Within-season trajectory.** Loveland 2025: 5.1 tgt/g season vs **7.6** final five; 10.3 vs **15.1** ppg.
- **Team passing environment + role-vs-efficiency divergence.** Jefferson 2025: target share .307 and
  air-yards share .401 (career highs) while catch rate .669→.596, YPT 9.96→7.43, MIN EPA/att +.100→−.216.
- **Age interactions for injured stars.** Young previously-elite players missing time were under-projected
  1.66–1.70×; the *older* equivalent cell ran 0.65×.

## Other empirical findings

- Training window: 2015+ worse in 7 of 8 cells. 2007+ with 6-yr-halflife recency weighting won.
- Base-year choice: most recent season beats prior healthy season at every games count.
- Honest OOS R²: h=1 WR 0.587, TE 0.530, RB 0.475, QB 0.428. h=4 RB 0.245.
- Aging (expected-value retention, attrition included): RB 0.94 at 24 → 0.59 at 29. QB nearly flat.
- College production adds nothing beyond draft capital (R² 0.411 → 0.385). Holds in the "stated" subset
  of the source file, so measurement error is not the explanation: WR college production correlates +0.13
  with rookie points there, draft pick alone correlates **+0.75**.

## Rejected (tested, did not help)

Dropping the `last_pts` learner; monotone constraints on availability; seed averaging for the Wilson case;
restricted feature set for the games model; expert/analyst rankings as a model input (Brady's call, and it
would have broken the model/market separation).

## Known limits

- Injured established starters still somewhat under-projected; flagged via Sample Flag.
- No historical college data worth using; no 2026 combine results.
- ADP covers Sleeper's top 200 only. Rounds 9–12 survival leans on extrapolated ADP — read as rough.
- Forward-looking QB change (7 teams changed starters: ATL, CLE, IND, LV, MIA, MIN, NYJ — MIN Wentz→Kyler
  Murray directly affects Jefferson) is knowable from depth charts and still not wired in. Highest-value
  remaining addition.
- QB multi-horizon shrinkage (see above) identified but deliberately not applied pre-draft.

Pipeline at `/home/claude/proj`: build_data → add_context → features → stack → stackfix → predict2 →
value → wb_prep → build_workbook → append_sheets/docs/diag → finalize → build_simple → sim → sim_sheet.
ADP capture in `adp/` (sleeper_adp{,_2,_3}.csv → sleeper_adp_all.csv → join_adp.py → finalize_adp.py).
