# Where a spread-based error bar beats a constant one: protocol

**Status: frozen before any abdomen or liver landmark error was seen**, with
`scripts/learned_vs_constant.py`, its test and
`results/learned_vs_constant/development.json`. The abdomen and liver run
(49440826587) was still going and had pushed no results branch.

## Why

On Lung-DIR-QA a constant error bar is about as well calibrated as the
spread-based one (LECE 1.26 and 1.31 mm for a constant, inside the published
0.41 to 1.34 mm range; [open_lung_calibration_result.md](open_lung_calibration_result.md)).
Calibration is the floor any error bar must reach, so it cannot show what the
spread adds. This addendum asks where the spread-based bar does better, with
every bar given the same coverage.

## Bars

Each bar is calibrated **leave one case out** inside the cohort being scored, so
the held-out case never calibrates its own bar, and all three reach about the
same pooled coverage (target 90%).

* **Constant:** one radius, the split-conformal 90% quantile of landmark error.
* **Scaled:** radius `q × spread`, `q` the conformal 90% quantile of error / spread.
* **Grouped (learned bar v2):** group-conditional conformal (Gibbs, Cherian and
  Candès 2023, arXiv 2305.12616, finite-group case): landmarks are put in five
  groups by the within-case quintile of spread, and each group gets its own `q`.

Conformal quantile: the `ceil((n + 1) × 0.9)`-th smallest score.

## Outcomes

Per case, then the median over cases with the frozen case bootstrap
(`open_lung.bootstrap_median_interval`, 10,000 replicates).

* **Primary, per cohort:** the log ratio of mean radius, grouped over constant.
  **Grouped is sharper** if the 95% interval of the median is below 0 *and* the
  grouped bar's pooled coverage is no more than 0.02 below the constant bar's.
  Wider if the interval is above 0; otherwise no established gain.
* (a) Ranking: normalized AURC of spread (0 = perfect, 1 = random; a constant is 1).
* (b) Sharpness: mean and 90th-percentile radius of each bar, and their log
  ratios to the constant bar.
* (c) Tail coverage: coverage among the top fifth of landmarks by true error and
  by spread, within each case; grouped minus constant.
* (d) Per-case coverage spread: SD over cases of per-case coverage, grouped
  minus constant, with a case bootstrap interval.

## Data

* **Development:** elastix lung records (Lung-DIR-QA 29 cases and POPI 5 cases,
  primary reading). The choices above (90%, five groups, the top fifth, the 0.02
  guard) were fixed here.
* **Test:** every complete abdomen and liver elastix record. Abdomen primary
  reading; liver primary reading, with the two sensitivity readings reported next
  to it. No other reading or cohort is added after the results are seen.

Command after the run lands:

```
python scripts/learned_vs_constant.py test --target results/abdomen_liver_elastix/cases \
    --out results/learned_vs_constant/abdomen_liver.json
```

## Development result (lung, seen before freezing)

The primary was first drafted as tail coverage (c). The lung development data
showed no difference there (Lung-DIR-QA: median grouped minus constant −0.01,
interval −0.02 to +0.05) and a clear gain in sharpness, so sharpness was made
primary before freezing. This choice used lung data only.

| Lung-DIR-QA, 29 cases | Constant | Scaled | Grouped |
| --- | ---: | ---: | ---: |
| Pooled coverage | 89.4% | 89.6% | 89.5% |
| Median per-case mean radius (mm) | 15.3 | 9.7 | 9.4 |
| Median per-case p90 radius (mm) | 15.3 | 18.7 | 16.3 |

* Primary: grouped mean radius 0.62× constant (log ratio −0.49, interval −0.73
  to −0.32), narrower in 23 of 29 cases, coverage guard met: **grouped sharper**.
* Ranking: median nAURC of spread 0.27 (0.21 to 0.34).
* Per-case coverage SD 0.13 grouped vs 0.16 constant (difference interval −0.06
  to +0.01): no established difference.
* POPI (5 cases): no established gain (ratio 1.13, interval spans 1). POPI has
  smaller errors and fewer landmarks; it is reported, not tested.

The constant bar's radius is large on Lung-DIR-QA because a few cases with large
errors set the pooled quantile; the spread bar narrows in the many cases where
registration went well and widens where it did not. That is the claim under test.

## Limits

* Leave-one-case-out calibration uses the target cohort's own landmarks. It
  answers "at matched coverage, which bar is sharper", not "does a lung-fitted
  bar transfer". Transfer is the abdomen/liver protocol's own question.
* Abdomen and liver landmarks were placed with registration help; agreement with
  them is agreement with that pipeline.
* Grouped and scaled bars use the same spread; the grouped bar adds only the
  per-quintile correction.
