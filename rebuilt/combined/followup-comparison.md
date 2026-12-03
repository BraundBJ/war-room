# Expanded rookie study: descriptive comparison and exploratory forward test

Source: immutable combined archive at `586417ef57383caa739cf163bb684c21be183ecc`; original curves from production backup `7f7546943d984a81299258e7ac1d68bdc16534c1`. No new crawling, identifiers, or production changes. 664 qualifying drafts, 23,461 mapped rookie selections, five fully observed classes (2019–23), three with five-year production. 11,937 unresolved selection rows in the combined archive. The sample is not random. Repeated draft selections are not independent career outcomes.

## Slot comparison
Legacy and candidate three-year totals are points above their respective replacement thresholds; these thresholds and inclusion of partial seasons may differ. This is descriptive, not a like-for-like backtest. Hit rates are class-balanced; interval estimates from the archive are unstable with five classes. Year 4/5 ratios are descriptive matched-three-class estimates relative to year 3, not predictions.

|Slot|Legacy 3y|Candidate 3y|Sustained hit|Interval|Unique players|Effective players|Y4/Y3|Y5/Y3|
|---|---:|---:|---:|---|---:|---:|---:|---:|
|1.01|185.05|241.40|78.24%|49.67–95.39%|24|4.40|1.74|0.84|
|1.02|185.05|228.48|74.20%|64.93–83.48%|38|8.47|1.39|1.52|
|1.03|155.23|151.91|54.07%|40.92–68.65%|48|11.99|1.12|1.49|
|1.04|117.63|126.26|54.57%|41.37–65.80%|49|18.86|1.03|1.18|
|1.05|110.25|113.60|49.79%|45.06–55.85%|55|18.81|0.80|1.18|
|1.06|110.19|112.46|42.53%|31.03–53.89%|57|22.35|0.91|1.15|
|1.07|102.60|111.52|38.46%|23.58–55.48%|67|25.74|0.77|1.03|
|1.08|90.44|95.93|33.83%|24.10–47.00%|66|31.22|0.79|1.06|
|1.09|78.13|92.60|24.62%|15.75–36.54%|78|30.55|0.67|0.81|
|1.10|70.28|67.71|19.12%|14.20–24.24%|79|32.36|0.49|0.67|
|1.11|66.57|62.01|16.78%|10.97–23.99%|80|36.92|0.66|0.89|
|1.12|59.48|60.82|17.56%|9.43–27.65%|87|40.78|0.71|0.80|
|2.01|52.96|59.05|21.45%|8.05–36.69%|92|42.14|0.52|0.64|
|2.02|52.08|56.50|22.10%|10.49–39.25%|87|42.94|0.62|0.83|
|2.03|49.46|48.65|18.16%|6.92–35.48%|86|46.98|0.64|0.65|
|2.04|46.69|45.02|15.74%|6.76–26.12%|91|46.68|0.81|0.63|
|2.05|45.38|45.02|16.66%|12.10–21.21%|93|49.79|0.81|0.61|
|2.06|41.91|45.02|16.47%|10.51–24.08%|92|50.90|0.64|0.53|
|2.07|39.88|41.26|12.63%|8.08–17.80%|105|53.74|0.97|0.58|
|2.08|37.64|40.79|13.93%|11.54–16.26%|104|53.86|0.68|0.56|
|2.09|37.54|36.61|12.54%|8.17–18.12%|101|50.15|0.95|0.71|
|2.10|36.05|36.61|12.42%|6.83–19.43%|108|51.89|0.81|0.46|
|2.11|34.58|33.36|10.11%|6.91–13.51%|108|53.29|1.04|0.62|
|2.12|34.55|32.85|12.77%|7.52–17.85%|113|58.68|0.75|0.56|
|3.01|30.01|29.40|8.29%|3.17–13.89%|113|56.18|0.81|0.57|
|3.02|29.10|26.23|6.44%|1.90–11.28%|122|62.33|1.22|0.62|
|3.03|28.30|25.74|8.78%|4.08–13.49%|125|65.02|0.81|0.53|
|3.04|25.62|22.32|5.93%|1.11–10.76%|127|65.26|1.09|0.84|
|3.05|23.47|17.98|3.77%|0.98–6.57%|126|61.47|1.13|0.72|
|3.06|21.31|17.92|3.67%|0.94–6.39%|126|64.99|1.67|1.02|
|3.07|20.78|17.92|5.90%|2.56–9.35%|131|68.32|0.75|0.45|
|3.08|19.04|15.81|3.03%|0.94–5.12%|134|69.54|1.40|0.72|
|3.09|18.28|15.81|3.66%|0.94–6.32%|133|70.30|1.18|0.69|
|3.10|17.96|15.81|3.84%|1.71–5.80%|131|70.19|0.91|0.51|
|3.11|17.42|14.27|2.87%|0.26–5.62%|133|70.57|1.20|0.73|
|3.12|17.27|14.27|3.09%|0.43–5.76%|137|78.85|1.45|0.81|

## Exploratory completed-label walk-forward
Training outcomes must have completed by the end of the season preceding the test draft (train class + label years − 1 < test class). At least two training classes. Compare equal-class-weight per-slot mean, round mean, monotonic slot mean, and fixed 50% shrinkage toward round mean followed by decreasing isotonic regression. No hyperparameter optimization. MAE across 36 slots. Same-class slots are correlated; do not use as independent replicates. This relaxes the original minimum training class threshold solely for exploration and does not supersede the original empty eligible holdout report.

|Metric|Test class|Training classes|Round baseline|Slot mean|Monotonic|50% shrink + monotonic|
|---|---:|---:|---:|---:|---:|---:|
|vor1|2021|2|8.6235|7.2639|6.8520|7.7182|
|vor1|2022|3|7.1644|5.3828|5.3435|5.3435|
|vor1|2023|4|7.8093|5.3289|5.3025|6.0760|
|cum_vor3|2023|2|35.5137|32.4584|30.6734|32.1447|
|sustained_hit|2023|2|0.1412|0.1156|0.1062|0.1205|

## Decision
No production curve promotion. One exploratory three-year test class is not enough for a generalizable five-year asset valuation; none of these tests validates actual trade-market pricing. The original curves and future-only policy remain in place. A consistent replacement-level re-score of both studies and further independent completed classes are necessary before replacing production values.
