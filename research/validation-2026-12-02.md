# Validation results — 2026-12-02 Eastern
Successful full preview: https://github.com/BraundBJ/war-room/actions/runs/47036804271
Artifact: https://github.com/BraundBJ/war-room/actions/runs/47036804271/artifacts/15687880992

20,842 matched player-horizon rows; 2,700 latest-origin holdout rows. Three-year comparisons on 2,828 matched player-origin rows, horizons 1–3, before subsequent age-curve adjustments. The original-formula row is a formula ablation using revised forecasts, not a complete rerun of the production model. MAE measures weighted above-replacement fantasy points, not site valuation units.

| method | contender MAE | contender Spearman | rebuilder MAE | rebuilder Spearman |
|---|---:|---:|---:|---:|
| Original formula ablation | 5.929250 | .576933 | 16.496222 | .571736 |
| Revised 35% premium | 5.360254 | .580112 | 15.246139 | .573708 |
| No premium | 5.068095 | .638356 | 14.536630 | .636274 |
| Observed PPG baseline | 5.979078 | .622916 | 17.274549 | .621566 |
| Direct value model | 6.744833 | .559006 | 19.628064 | .557731 |

All four horizon-specific tuning tests selected zero premium; latest-origin MAEs (0%, 35%): h0 2.7245, 2.8721; h1 6.9232, 7.3136; h2 7.3591, 7.8515; h3 5.7285, 5.9785. Direct games regression improved games MAE in horizons 0–2 but not 3; not promoted without testing downstream value effects. Zero premium is applied consistently to player values and team simulation as a candidate, with version bumped. No result establishes superiority for dynasty trade-market returns, complete five-year model including age adjustments, or championship predictions. No production merge. Browser smoke tests and final value comparisons still required.

## Future-only draft capital (December 3, 2026)
User-selected policy: rookie picks contribute zero contender value and positive future value only; both manual trade scales and the raw future draft-capital change are shown. This is a preference about time horizon, not an empirically estimated trade-market price. Pick-only trades cannot change current lineup or playoff odds. Automated contender suggestions do not offer picks as free assets; users can assess them manually or use the future goal. Original normalized rebuilder season weights and legacy year 4–5 multipliers (1.00 and 0.95 times year 3) are restored; the latter are assumptions, not measured outcomes. The original saved rookie curves remain unchanged, with reconstructed research retained separately on rookie-combined-validation. The reconstructed sample had insufficient completed-label independent classes to promote a replacement. Saved curves do not specify the historical replacement thresholds; revised waiver-based player replacement and scale changes may still affect comparability. Treat future pick scores as provisional and review their changes relative to the preserved snapshot before merge. The current-season contender production window for rostered players is otherwise unchanged. Browser QA must run against this exact new preview, not the prior preview artifact. No production merge before successful full build, browser and comparison review.
