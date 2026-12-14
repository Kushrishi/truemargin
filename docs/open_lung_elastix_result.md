# Open lung-CT landmark result: elastix backbone

**Status: complete under the [frozen protocol](open_lung_elastix_protocol.md).**
34 of 36 cases were scored; POPI `bh` and Lung-DIR-QA `case28` are not assessable
(see Deviations). Records: `results/open_lung_elastix/cases/`; aggregate:
`results/open_lung_elastix/summary.json`; paired comparison:
`results/open_lung_elastix/compare.json`; run: `results/open_lung_elastix/RUN.json`
(run 49253592803, attempt 1, commit `59acefb`). The tables below are generated
from those files by `scripts/open_lung_report.py`, and `--check` fails if they
disagree. The [baseline result](open_lung_landmark_result.md) is unchanged.

## Summary

* **The elastix backbone is much more accurate than the baseline on the same
  landmarks.** Median case mean landmark error over paired cases falls from
  7.20 mm to 3.32 mm on Lung-DIR-QA (29 cases; paired median difference −2.71 mm,
  95% case-bootstrap interval −4.19 to −1.55; better in 22 of 29) and from
  6.79 mm to 1.44 mm on POPI (5 cases; −5.39 mm, −11.15 to −2.79; better in 5 of
  5). On POPI the range of case mean error is 1.2 to 2.8 mm, on a 2 mm analysis
  grid.
* **With the stronger backbone, the ensemble spread ranks its own error better.**
  On Lung-DIR-QA the median within-case Spearman is 0.61 (0.56 to 0.70), positive
  in all 29 cases, against 0.32 for the baseline; the paired difference is 0.29
  (0.10 to 0.56). On POPI it is 0.50 (0.08 to 0.63), with no established
  difference from the baseline's 0.48.
* **Against simpler signals:** on Lung-DIR-QA the spread beats displacement size,
  Jacobian deviation and image residual, and shows no established difference
  from inverse-consistency error (median 0.67; paired difference −0.02, −0.05 to
  0.01). On POPI it beats Jacobian deviation and image residual and shows no
  established difference from inverse consistency or displacement size.
* **Calibrated radii become usable at 90%.** On the Lung-DIR-QA evaluation half,
  the spread-based radius covers 97.9% of landmarks on average and 89.3% in the
  worst case, with a median radius of 9.3 mm. At 95% the threshold is infinite
  for every signal, as in the baseline.

![Within-case Spearman correlation with landmark error for each case, elastix backbone](figures/open_lung_elastix_case_rho.png)

*Each column is a case, ordered by the spread correlation. Spread is a blue
circle, inverse-consistency error an orange square, displacement size a green
triangle. The tables below carry the same numbers.*

## Results

<!-- BEGIN GENERATED: scripts/open_lung_report.py -->

### Paired comparison with the baseline

| Cohort | Paired cases | Comparison | Baseline median | Elastix median | Elastix minus baseline (median, 95% CI) | Elastix better | Sign test p | Verdict |
| --- | ---: | --- | ---: | ---: | --- | ---: | ---: | --- |
| Lung-DIR-QA | 29 | Case mean landmark error (mm) | 7.20 | 3.32 | -2.71 (-4.19 to -1.55) | 22 of 29 | 0.0081 | elastix more accurate |
| Lung-DIR-QA | 29 | Spread vs own error (Spearman) | 0.32 | 0.61 | 0.29 (0.10 to 0.56) | 24 of 29 | 0.0005 | elastix spread ranks better |
| POPI / CREATIS | 5 | Case mean landmark error (mm) | 6.79 | 1.44 | -5.39 (-11.15 to -2.79) | 5 of 5 | 0.0625 | elastix more accurate |
| POPI / CREATIS | 5 | Spread vs own error (Spearman) | 0.48 | 0.50 | -0.02 (-0.51 to 0.19) | 2 of 5 | 1.0000 | no established difference |

Lung-DIR-QA cases not paired: case28.

POPI / CREATIS cases not paired: bh.

### Ranking of real landmark error

#### Lung-DIR-QA

Assessable cases: 29 of 30 (not assessable: case28); landmarks analysed: 36,941.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.61 | 0.56 to 0.70 | 29 of 29 | 0.27 | 330 | target | – |
| Displacement size | 0.17 | – | 23 of 29 | 0.84 | 2032 | 0.45 (0.39 to 0.48) | spread better |
| Inverse-consistency error | 0.67 | – | 28 of 29 | 0.24 | 345 | -0.02 (-0.05 to 0.01) | no established difference |
| Jacobian deviation | 0.25 | – | 29 of 29 | 0.69 | 1618 | 0.35 (0.29 to 0.42) | spread better |
| Image residual | 0.34 | – | 29 of 29 | 0.51 | 1144 | 0.25 (0.23 to 0.33) | spread better |

Sign test for spread (one-sided): p < 0.0001.

#### POPI / CREATIS

Assessable cases: 5 of 6 (not assessable: bh); landmarks analysed: 507.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.50 | 0.08 to 0.63 | 5 of 5 | 0.37 | 10 | target | – |
| Displacement size | 0.06 | – | 5 of 5 | 0.96 | 28 | 0.39 (-0.07 to 0.59) | no established difference |
| Inverse-consistency error | 0.41 | – | 5 of 5 | 0.37 | 11 | -0.03 (-0.09 to 0.09) | no established difference |
| Jacobian deviation | 0.21 | – | 4 of 5 | 1.03 | 24 | 0.22 (0.07 to 0.36) | spread better |
| Image residual | 0.22 | – | 5 of 5 | 0.70 | 22 | 0.10 (0.01 to 0.33) | spread better |

Sign test for spread (one-sided): p = 0.0312.

### Index-convention sensitivity (Lung-DIR-QA)

#### Lung-DIR-QA (sensitivity_all_zero_based)

Assessable cases: 29 of 30 (not assessable: case28); landmarks analysed: 36,941.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.61 | 0.56 to 0.70 | 29 of 29 | 0.27 | 327 | target | – |
| Displacement size | 0.16 | – | 23 of 29 | 0.85 | 2038 | 0.44 (0.39 to 0.47) | spread better |
| Inverse-consistency error | 0.67 | – | 28 of 29 | 0.24 | 349 | -0.02 (-0.06 to 0.01) | no established difference |
| Jacobian deviation | 0.26 | – | 29 of 29 | 0.67 | 1609 | 0.36 (0.29 to 0.40) | spread better |
| Image residual | 0.32 | – | 29 of 29 | 0.57 | 1143 | 0.29 (0.21 to 0.36) | spread better |

Sign test for spread (one-sided): p < 0.0001.

### Registration accuracy of the elastix backbone

| Cohort | Cases | Median of case mean error before registration (mm) | Median of case mean error after (mm) | Range of case mean error after (mm) |
| --- | ---: | ---: | ---: | --- |
| Lung-DIR-QA | 29 | 15.1 | 3.3 | 0.5 to 18.1 |
| POPI / CREATIS | 5 | 7.3 | 1.4 | 1.2 to 2.8 |

### Calibrated radii (Lung-DIR-QA, secondary)

| Signal | Nominal | Mean case coverage | Lowest case coverage | Median of case median radius (mm) | Largest case median radius (mm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ensemble spread | 90% | 97.9% | 89.3% | 9.3 | 33.4 |
| Ensemble spread | 95% | 100.0% | 100.0% | infinite | infinite |
| Inverse-consistency error | 90% | 95.2% | 82.7% | 4.0 | 70.4 |
| Inverse-consistency error | 95% | 100.0% | 100.0% | infinite | infinite |
| Displacement size | 90% | 96.3% | 83.5% | 26.8 | 56.3 |
| Displacement size | 95% | 100.0% | 100.0% | infinite | infinite |

Calibration cases used: 15; evaluation cases used: 14.

<!-- END GENERATED -->

## How this compares with published work

* **Accuracy.** Published lung registration methods report about 1 to 2 mm mean
  landmark error on DIR-Lab 4DCT at full resolution. This study did not run on
  DIR-Lab and used a 2 mm grid, so the numbers are not directly comparable. On
  POPI, the elastix backbone reaches a median case mean error of 1.44 mm.
* **Error estimation.** Sokooti et al. (MICCAI 2016 / MedIA 2019; read in part)
  and Eppenhof & Pluim (J Med Imaging 2018; read in part) train models that
  output registration error in millimetres and report mean absolute error or RMS
  difference from landmark error. TrueMargin's spread is untrained and is scored
  on how well it orders landmarks by error, so there is no shared number to
  compare. A head-to-head would need their trained models run on these cases;
  that was not done.

## Deviations from the protocol

* **Two cases not assessable without a rerun.** All four registration jobs for
  POPI `bh` (300 × 300 × 161 grid) and Lung-DIR-QA `case28` (250 × 250 × 229) ended
  with the runner shutting down ("The hosted runner lost communication with the
  server" or "The runner has received a shutdown signal"), after 11 to 52 minutes.
  These are the two largest grids. A local check on a synthetic 250 × 250 × 229
  volume with the same parameter file, in a container with 15 GB of memory, showed
  the process growing past 11 GB during the first registration until the kernel
  killed it for lack of memory. A rerun with the same settings on the same
  16 GB runners would very likely fail the same way, so the one allowed rerun was
  not used; both cases are reported as not assessable. Changing settings to make
  them fit would be a protocol change and was not done.
* **Runtime.** Registrations were faster than the probe suggested: the median
  member took 202 s (longest 1,871 s), and the whole run took just under 6 hours.

## Limitations

* Results cover 29 of 30 Lung-DIR-QA cases and 5 of 6 POPI cases; the two missing
  cases are the largest images, so the result may not hold for the largest
  fields of view.
* Lung-DIR-QA landmarks come from a registration-assisted pipeline; agreement
  with them is agreement with that pipeline, not with manual annotation.
* The ranking comparison is between two different registrations: each spread is
  scored against its own error. It does not show that either spread would rank
  the other backbone's error.
* With 5 POPI cases, the POPI intervals are wide.
* The analysis grid is 2 mm for both backbones.

## Not claimed

* That the ensemble spread is better than inverse-consistency error; neither
  cohort shows a difference.
* Accuracy comparable with published DIR-Lab results.
* That the 90% calibrated radius holds per case; the lowest case coverage is
  89.3%, and the 95% threshold is infinite.
* Anything about POPI `bh` or Lung-DIR-QA `case28`.

## Reproduce

```bash
python scripts/open_lung_analyze.py results/open_lung_elastix/cases --out /tmp/summary.json
python scripts/open_lung_backbone_compare.py results/open_lung/cases \
  results/open_lung_elastix/cases --out /tmp/compare.json
python scripts/open_lung_report.py results/open_lung_elastix/summary.json \
  --doc docs/open_lung_elastix_result.md --compare results/open_lung_elastix/compare.json \
  --backbone "the elastix backbone" --check
```
