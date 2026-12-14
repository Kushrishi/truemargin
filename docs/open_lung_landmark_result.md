# Open lung-CT landmark result

**Status: complete under the [frozen protocol](open_lung_landmark_protocol.md).**
35 of 36 cases were scored; POPI `bh` hit the job time limit twice and is not
assessable. Records: `results/open_lung/cases/` (one JSON file per case);
aggregate: `results/open_lung/summary.json`; runs: `results/open_lung/RUN.json`.
Every number in the tables below is generated from `summary.json` by
`scripts/open_lung_report.py`, and `--check` fails if the tables and the file
disagree.

## Summary

* **On 30 Lung-DIR-QA cases (37,855 landmarks), the ensemble spread ranks real
  landmark error better than chance in most cases, but only moderately.** The
  median within-case Spearman correlation is 0.32 (95% case-bootstrap interval
  0.09 to 0.45); 23 of 30 cases are positive (one-sided sign test p = 0.0026).
  The index-convention sensitivity reading gives almost the same numbers.
* **On 5 POPI cases (507 landmarks)** the median is 0.48 (0.10 to 0.79), all five
  positive (p = 0.031). Five cases are too few to say more.
* **Against simpler signals, spread beats only displacement size** (Lung-DIR-QA:
  median paired difference 0.21, interval 0.09 to 0.32). Against inverse
  consistency, image residual and Jacobian deviation there is no established
  difference in either cohort. Inverse-consistency error has the higher median
  correlation on Lung-DIR-QA (0.45 against 0.32), but the paired interval
  (−0.28 to 0.04) contains zero, so this study does not show either signal is
  better.
* **The frozen registration is coarse on lung CT.** The median case mean landmark
  error falls from 15.8 mm to 7.4 mm on Lung-DIR-QA (range after 2.1 to 29.5 mm)
  and from 7.3 mm to 6.8 mm on POPI. Published lung methods reach about 1 to 2 mm
  on DIR-Lab. The ranking result is therefore about the error of a weak
  registration; a [second, pre-registered study](open_lung_elastix_protocol.md)
  repeats it with a stronger published backbone.
* **Calibrated radii are not useful here.** At 90% nominal, the spread-based
  radius covers 94.9% of landmarks on average but only 45.0% in the worst case,
  with a median radius of 65.8 mm. At 95% every signal's threshold is infinite.

![Within-case Spearman correlation with landmark error for each case](figures/open_lung_case_rho.png)

*Each column is a case, ordered by the spread correlation. Spread is a blue
circle, inverse-consistency error an orange square, displacement size a green
triangle. The tables below carry the same numbers.*

## Results

<!-- BEGIN GENERATED: scripts/open_lung_report.py -->

### Ranking of real landmark error

#### Lung-DIR-QA

Assessable cases: 30 of 30; landmarks analysed: 37,855.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.32 | 0.09 to 0.45 | 23 of 30 | 0.68 | 1761 | target | – |
| Displacement size | -0.01 | – | 14 of 30 | 0.94 | 2486 | 0.21 (0.09 to 0.32) | spread better |
| Inverse-consistency error | 0.45 | – | 24 of 30 | 0.51 | 1083 | -0.06 (-0.28 to 0.04) | no established difference |
| Jacobian deviation | 0.25 | – | 23 of 30 | 0.79 | 1465 | -0.05 (-0.21 to 0.29) | no established difference |
| Image residual | 0.23 | – | 29 of 30 | 0.74 | 1648 | -0.01 (-0.18 to 0.10) | no established difference |

Sign test for spread (one-sided): p = 0.0026.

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

Assessable cases: 30 of 30; landmarks analysed: 37,855.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.33 | 0.09 to 0.45 | 23 of 30 | 0.68 | 1764 | target | – |
| Displacement size | -0.01 | – | 14 of 30 | 0.94 | 2486 | 0.21 (0.09 to 0.32) | spread better |
| Inverse-consistency error | 0.45 | – | 24 of 30 | 0.51 | 1100 | -0.06 (-0.27 to 0.04) | no established difference |
| Jacobian deviation | 0.25 | – | 23 of 30 | 0.78 | 1455 | -0.05 (-0.21 to 0.28) | no established difference |
| Image residual | 0.23 | – | 29 of 30 | 0.74 | 1637 | -0.01 (-0.15 to 0.12) | no established difference |

Sign test for spread (one-sided): p = 0.0026.

### Registration accuracy of the frozen estimator

| Cohort | Cases | Median of case mean error before registration (mm) | Median of case mean error after (mm) | Range of case mean error after (mm) |
| --- | ---: | ---: | ---: | --- |
| Lung-DIR-QA | 30 | 15.8 | 7.4 | 2.1 to 29.5 |
| POPI / CREATIS | 5 | 7.3 | 6.8 | 4.0 to 13.9 |

### Calibrated radii (Lung-DIR-QA, secondary)

| Signal | Nominal | Mean case coverage | Lowest case coverage | Median of case median radius (mm) | Largest case median radius (mm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ensemble spread | 90% | 94.9% | 45.0% | 65.8 | 558.3 |
| Ensemble spread | 95% | 100.0% | 100.0% | infinite | infinite |
| Inverse-consistency error | 90% | 93.2% | 44.7% | 42.5 | 402.6 |
| Inverse-consistency error | 95% | 100.0% | 100.0% | infinite | infinite |
| Displacement size | 90% | 84.6% | 44.0% | 21.6 | 99.6 |
| Displacement size | 95% | 100.0% | 100.0% | infinite | infinite |

Calibration cases used: 15; evaluation cases used: 15.

<!-- END GENERATED -->

## How this compares with published work

These studies are the closest comparables found. None reports the quantity
measured here (per-case rank correlation between an uncertainty signal and real
landmark error), so the comparison is qualitative.

| Study | What it predicts, on what | Reported accuracy | How far it was read |
| --- | --- | --- | --- |
| Sokooti et al., MICCAI 2016 / MedIA 2019 | Registration error magnitude by a regression forest whose features include a random-initialization ensemble spread (`stdT`); chest CT (SPREAD, DIR-Lab) | mean absolute error 1.07 ± 1.86 mm on SPREAD, 1.76 ± 2.59 mm across databases | partial (ar5iv) |
| Eppenhof & Pluim, J Med Imaging 2018 | Registration error by a CNN; lung CT including the CREATIS/POPI cases | RMS difference 0.66 mm from landmark error, for errors under 4 mm | partial (PMC) |
| Criscuolo et al., Med Phys 2024 | The Lung-DIR-QA landmarks themselves | landmark error 0.4 ± 0.3 mm on digital phantoms | abstract |

Those methods are trained to output error in millimetres and are evaluated on
registrations far more accurate than this one. TrueMargin's spread is untrained
and is scored only on whether it orders landmarks by error. A fair head-to-head
would need their trained models on these cases; that was not done.

## Deviations from the protocol

* **Reruns.** Lung-DIR-QA `case11` and `case18` failed in the first run with "The
  hosted runner lost communication with the server". Under the one-rerun rule
  they were run again unchanged (run 49179917898) and completed.
* **Job time limit.** POPI `bh` (the largest grid, 300 × 300 × 161) was cancelled
  at the 340-minute job limit in the first run. The limit was raised to 355
  minutes (#125; operational, no scoring change) and `bh` was run once more (run
  49189770681). It was cancelled again at 355 minutes, so by the protocol it is
  final as not assessable.
* **Cancelled pending runs.** Two rerun dispatches (49165862617, 49179894298) were
  cancelled by the workflow's concurrency group before they ran, and one
  accidental dispatch (49189720602) was cancelled by hand before any case ran. No
  record came from any of them.

## Limitations

* The registration error is large, so these results say little about how the
  spread behaves around an accurate registration.
* Lung-DIR-QA landmarks come from a registration-assisted pipeline; agreement
  with them is agreement with that pipeline, not with manual annotation.
* Correlations vary widely between cases (from about −0.3 to 0.9), and the
  intervals are wide. With 5 assessable POPI cases, the POPI result is weak.
* All images were analysed on a 2 mm grid, which limits the accuracy of every
  method in this study.

## Not claimed

* That the ensemble spread is a better uncertainty signal than inverse
  consistency, image residual or Jacobian deviation on real lung CT.
* That the calibrated radii give usable per-case coverage.
* Any accuracy comparable with published lung registration methods.
* That these results transfer to other anatomy or other registration settings.

## Reproduce

```bash
python scripts/open_lung_analyze.py results/open_lung/cases --out /tmp/summary.json
python scripts/open_lung_report.py results/open_lung/summary.json --check
```

The case records were produced by `.github/workflows/open-lung-landmark-study.yml`
(runs listed in `RUN.json`) and copied unchanged by
`.github/workflows/open-lung-publish-results.yml`.
