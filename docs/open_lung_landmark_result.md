# Open lung-CT landmark result

**Status: DRAFT — interim records only (run 49152356643); reruns pending.**

<!-- BEGIN GENERATED: scripts/open_lung_report.py -->

### Ranking of real landmark error

#### Lung-DIR-QA

Assessable cases: 28 of 30 (not assessable: case11, case18); landmarks analysed: 35,152.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.36 | 0.10 to 0.47 | 22 of 28 | 0.64 | 1513 | target | – |
| Displacement size | 0.01 | – | 14 of 28 | 0.89 | 2205 | 0.20 (0.07 to 0.38) | spread better |
| Inverse-consistency error | 0.45 | – | 23 of 28 | 0.51 | 921 | -0.06 (-0.28 to 0.05) | no established difference |
| Jacobian deviation | 0.25 | – | 22 of 28 | 0.79 | 1396 | 0.02 (-0.20 to 0.35) | no established difference |
| Image residual | 0.23 | – | 27 of 28 | 0.74 | 1499 | 0.00 (-0.14 to 0.13) | no established difference |

Sign test for spread (one-sided): p = 0.0019.

#### POPI / CREATIS

Assessable cases: 5 of 6 (not assessable: bh); landmarks analysed: 507.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.48 | 0.10 to 0.79 | 5 of 5 | 0.60 | 12 | target | – |
| Displacement size | 0.25 | – | 5 of 5 | 0.63 | 19 | 0.07 (-0.12 to 0.42) | no established difference |
| Inverse-consistency error | 0.28 | – | 5 of 5 | 0.75 | 15 | 0.10 (-0.01 to 0.65) | no established difference |
| Jacobian deviation | -0.05 | – | 1 of 5 | 0.93 | 39 | 0.53 (-0.02 to 1.36) | no established difference |
| Image residual | 0.36 | – | 5 of 5 | 0.58 | 24 | 0.16 (-0.26 to 0.38) | no established difference |

Sign test for spread (one-sided): p = 0.0312.

### Index-convention sensitivity (Lung-DIR-QA)

#### Lung-DIR-QA (sensitivity_all_zero_based)

Assessable cases: 28 of 30 (not assessable: case11, case18); landmarks analysed: 35,152.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.36 | 0.09 to 0.47 | 22 of 28 | 0.64 | 1513 | target | – |
| Displacement size | 0.01 | – | 14 of 28 | 0.90 | 2207 | 0.20 (0.07 to 0.38) | spread better |
| Inverse-consistency error | 0.45 | – | 23 of 28 | 0.51 | 935 | -0.06 (-0.27 to 0.05) | no established difference |
| Jacobian deviation | 0.25 | – | 22 of 28 | 0.78 | 1391 | 0.03 (-0.20 to 0.34) | no established difference |
| Image residual | 0.23 | – | 27 of 28 | 0.74 | 1488 | 0.01 (-0.11 to 0.14) | no established difference |

Sign test for spread (one-sided): p = 0.0019.

### Registration accuracy of the frozen estimator

| Cohort | Cases | Median of case mean error before registration (mm) | Median of case mean error after (mm) | Range of case mean error after (mm) |
| --- | ---: | ---: | ---: | --- |
| Lung-DIR-QA | 28 | 14.7 | 7.1 | 2.1 to 29.5 |
| POPI / CREATIS | 5 | 7.3 | 6.8 | 4.0 to 13.9 |

### Calibrated radii (Lung-DIR-QA, secondary)

| Signal | Nominal | Mean case coverage | Lowest case coverage | Median of case median radius (mm) | Largest case median radius (mm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ensemble spread | 90% | 95.1% | 48.1% | 62.9 | 602.6 |
| Ensemble spread | 95% | 100.0% | 100.0% | infinite | infinite |
| Inverse-consistency error | 90% | 93.2% | 46.5% | 45.1 | 431.3 |
| Inverse-consistency error | 95% | 100.0% | 100.0% | infinite | infinite |
| Displacement size | 90% | 87.3% | 45.3% | 22.3 | 102.2 |
| Displacement size | 95% | 100.0% | 100.0% | infinite | infinite |

Calibration cases used: 14; evaluation cases used: 14.

<!-- END GENERATED -->
