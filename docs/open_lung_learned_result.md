# Open lung-CT landmark result: learned methods

**Status: complete under the [frozen protocol](open_lung_learned_protocol.md).**
All 36 cases were scored with uniGradICON, including the two cases that ran out
of time or memory with the earlier backbones. Records:
`results/open_lung_unigradicon/cases/`; aggregate:
`results/open_lung_unigradicon/summary.json`; paired comparisons:
`compare_baseline.json` and `compare_elastix.json` in the same folder; learned
predictor: `results/open_lung_learned/{baseline,elastix,unigradicon}.json`; run:
`results/open_lung_unigradicon/RUN.json` (run 49348425710, attempt 1, commit
`5269688`). The tables below are generated from those files by
`scripts/open_lung_report.py` and `scripts/open_lung_learned_table.py`; `--check`
fails if they disagree. The [baseline](open_lung_landmark_result.md) and
[elastix](open_lung_elastix_result.md) results are unchanged.

## Summary

* **The pretrained uniGradICON network registers these lungs about as well as
  elastix, in a fraction of the time.** Median case mean landmark error is
  2.45 mm on Lung-DIR-QA (30 cases) and 1.84 mm on POPI (6 cases). Against
  elastix on the 29 paired Lung-DIR-QA cases there is no established difference
  (2.21 against 3.32 mm; −0.10, −1.30 to 0.38); on the 5 paired POPI cases
  elastix is more accurate (1.44 against 1.88 mm; 0.49, 0.26 to 2.93). A
  member took a median 30 s on a CPU runner, against about 200 s for elastix,
  without instance optimization.
* **Its ensemble spread ranks its own error best of any backbone so far.** On
  Lung-DIR-QA the median within-case Spearman is 0.66 (0.62 to 0.72), positive
  in all 30 cases. On POPI it is 0.47 (0.29 to 0.72), positive in all 6.
* **With this backbone, spread beats inverse consistency** on Lung-DIR-QA
  (paired difference 0.15, 0.08 to 0.18), and it also beats displacement size,
  Jacobian deviation and image residual. On POPI it beats every signal except
  inverse consistency, where the difference is not established (0.11, −0.00 to
  0.38). See the note under Interpretation: this network is trained to be
  inverse consistent, which may make its round-trip check less informative.
* **A trained combination of signals helps when the backbone is good.** A random
  forest trained on the odd Lung-DIR-QA cases and tested on the even ones ranked
  error better than both spread (+0.05, 0.02 to 0.12) and inverse consistency
  (+0.04, 0.03 to 0.06) with elastix; with uniGradICON it beat inverse
  consistency but not spread; with the coarse baseline it beat neither. In
  millimetres, its error estimates beat a constant guess on Lung-DIR-QA for every
  backbone (elastix: 1.10 against 1.98 mm mean absolute error). The baseline and
  elastix parts were not blind (see the protocol).
* **Calibrated radii are the tightest so far.** At 90% nominal on the
  Lung-DIR-QA evaluation half, the spread radius covers 94.3% of landmarks on
  average and 79.8% in the worst case, with a median radius of 3.9 mm. At 95%
  the threshold is again infinite.

![Within-case Spearman correlation with landmark error for each case, uniGradICON backbone](figures/open_lung_unigradicon_case_rho.png)

*Each column is a case, ordered by the spread correlation. Spread is a blue
circle, inverse-consistency error an orange square, displacement size a green
triangle. The tables below carry the same numbers.*

## Results: uniGradICON backbone

<!-- BEGIN GENERATED: scripts/open_lung_report.py -->

### Paired comparison with the baseline

| Cohort | Paired cases | Comparison | Baseline median | uniGradICON median | uniGradICON minus baseline (median, 95% CI) | uniGradICON better | Sign test p | Verdict |
| --- | ---: | --- | ---: | ---: | --- | ---: | ---: | --- |
| Lung-DIR-QA | 30 | Case mean landmark error (mm) | 7.35 | 2.45 | -3.60 (-4.89 to -2.30) | 29 of 30 | 0.0000 | unigradicon more accurate |
| Lung-DIR-QA | 30 | Spread vs own error (Spearman) | 0.32 | 0.66 | 0.40 (0.18 to 0.63) | 24 of 30 | 0.0014 | unigradicon spread ranks better |
| POPI / CREATIS | 5 | Case mean landmark error (mm) | 6.79 | 1.88 | -5.13 (-8.22 to -2.30) | 5 of 5 | 0.0625 | unigradicon more accurate |
| POPI / CREATIS | 5 | Spread vs own error (Spearman) | 0.48 | 0.40 | 0.04 (-0.26 to 0.26) | 3 of 5 | 1.0000 | no established difference |

POPI / CREATIS cases not paired: bh.

### Paired comparison with Elastix

| Cohort | Paired cases | Comparison | Elastix median | uniGradICON median | uniGradICON minus Elastix (median, 95% CI) | uniGradICON better | Sign test p | Verdict |
| --- | ---: | --- | ---: | ---: | --- | ---: | ---: | --- |
| Lung-DIR-QA | 29 | Case mean landmark error (mm) | 3.32 | 2.21 | -0.10 (-1.30 to 0.38) | 15 of 29 | 1.0000 | no established difference |
| Lung-DIR-QA | 29 | Spread vs own error (Spearman) | 0.61 | 0.65 | -0.04 (-0.11 to 0.15) | 13 of 29 | 0.7111 | no established difference |
| POPI / CREATIS | 5 | Case mean landmark error (mm) | 1.44 | 1.88 | 0.49 (0.26 to 2.93) | 0 of 5 | 0.0625 | elastix more accurate |
| POPI / CREATIS | 5 | Spread vs own error (Spearman) | 0.50 | 0.40 | 0.11 (-0.19 to 0.42) | 3 of 5 | 1.0000 | no established difference |

Lung-DIR-QA cases not paired: case28.

POPI / CREATIS cases not paired: bh.

### Ranking of real landmark error

#### Lung-DIR-QA

Assessable cases: 30 of 30; landmarks analysed: 37,855.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.66 | 0.62 to 0.72 | 30 of 30 | 0.27 | 354 | target | – |
| Displacement size | 0.12 | – | 21 of 30 | 0.85 | 2127 | 0.49 (0.44 to 0.64) | spread better |
| Inverse-consistency error | 0.51 | – | 30 of 30 | 0.44 | 778 | 0.15 (0.08 to 0.18) | spread better |
| Jacobian deviation | 0.22 | – | 29 of 30 | 0.77 | 1874 | 0.41 (0.35 to 0.47) | spread better |
| Image residual | 0.35 | – | 29 of 30 | 0.57 | 1090 | 0.26 (0.19 to 0.36) | spread better |

Sign test for spread (one-sided): p < 0.0001.

#### POPI / CREATIS

Assessable cases: 6 of 6; landmarks analysed: 620.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.47 | 0.29 to 0.72 | 6 of 6 | 0.40 | 14 | target | – |
| Displacement size | 0.22 | – | 6 of 6 | 0.66 | 22 | 0.17 (0.02 to 0.46) | spread better |
| Inverse-consistency error | 0.33 | – | 6 of 6 | 0.60 | 17 | 0.11 (-0.00 to 0.38) | no established difference |
| Jacobian deviation | 0.06 | – | 3 of 6 | 0.94 | 43 | 0.34 (0.28 to 0.59) | spread better |
| Image residual | 0.33 | – | 6 of 6 | 0.72 | 32 | 0.13 (0.01 to 0.34) | spread better |

Sign test for spread (one-sided): p = 0.0156.

### Index-convention sensitivity (Lung-DIR-QA)

#### Lung-DIR-QA (sensitivity_all_zero_based)

Assessable cases: 30 of 30; landmarks analysed: 37,855.

| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC | Blind spots | Spread minus signal (median, 95% CI) | Verdict |
| --- | ---: | --- | ---: | ---: | ---: | --- | --- |
| Ensemble spread | 0.65 | 0.62 to 0.73 | 30 of 30 | 0.28 | 357 | target | – |
| Displacement size | 0.12 | – | 21 of 30 | 0.86 | 2131 | 0.49 (0.45 to 0.65) | spread better |
| Inverse-consistency error | 0.51 | – | 30 of 30 | 0.45 | 785 | 0.15 (0.08 to 0.18) | spread better |
| Jacobian deviation | 0.21 | – | 29 of 30 | 0.76 | 1860 | 0.41 (0.35 to 0.46) | spread better |
| Image residual | 0.32 | – | 29 of 30 | 0.58 | 1184 | 0.29 (0.23 to 0.40) | spread better |

Sign test for spread (one-sided): p < 0.0001.

### Registration accuracy of uniGradICON

| Cohort | Cases | Median of case mean error before registration (mm) | Median of case mean error after (mm) | Range of case mean error after (mm) |
| --- | ---: | ---: | ---: | --- |
| Lung-DIR-QA | 30 | 15.8 | 2.5 | 0.7 to 18.0 |
| POPI / CREATIS | 6 | 7.2 | 1.8 | 1.7 to 5.7 |

### Calibrated radii (Lung-DIR-QA, secondary)

| Signal | Nominal | Mean case coverage | Lowest case coverage | Median of case median radius (mm) | Largest case median radius (mm) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ensemble spread | 90% | 94.3% | 79.8% | 3.9 | 50.6 |
| Ensemble spread | 95% | 100.0% | 100.0% | infinite | infinite |
| Inverse-consistency error | 90% | 93.5% | 70.0% | 9.1 | 25.9 |
| Inverse-consistency error | 95% | 100.0% | 100.0% | infinite | infinite |
| Displacement size | 90% | 95.6% | 72.3% | 20.4 | 85.9 |
| Displacement size | 95% | 100.0% | 100.0% | infinite | infinite |

Calibration cases used: 15; evaluation cases used: 15.

<!-- END GENERATED -->

## Results: learned error predictor

<!-- BEGIN GENERATED: scripts/open_lung_learned_table.py -->

### Ranking: forest against single signals

| Backbone | Cohort | Cases | Forest | Spread | ICE | Forest minus spread (95% CI) | Verdict | Forest minus ICE (95% CI) | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- |
| Baseline | Lung-DIR-QA (even cases) | 15 | 0.55 | 0.40 | 0.73 | 0.21 (-0.19 to 0.52) | no established difference | -0.03 (-0.21 to 0.07) | no established difference |
| Baseline | POPI / CREATIS | 5 | 0.29 | 0.48 | 0.28 | -0.40 (-0.42 to 0.20) | no established difference | 0.02 (-0.31 to 0.23) | no established difference |
| Elastix | Lung-DIR-QA (even cases) | 14 | 0.70 | 0.58 | 0.67 | 0.05 (0.02 to 0.12) | forest better | 0.04 (0.03 to 0.06) | forest better |
| Elastix | POPI / CREATIS | 5 | 0.49 | 0.50 | 0.41 | 0.03 (-0.03 to 0.11) | no established difference | 0.02 (-0.06 to 0.11) | no established difference |
| uniGradICON | Lung-DIR-QA (even cases) | 15 | 0.74 | 0.67 | 0.55 | 0.04 (-0.01 to 0.12) | no established difference | 0.18 (0.12 to 0.20) | forest better |
| uniGradICON | POPI / CREATIS | 6 | 0.54 | 0.47 | 0.33 | 0.08 (-0.01 to 0.11) | no established difference | 0.19 (0.10 to 0.37) | forest better |

Values are medians of within-case Spearman correlations with landmark error.

### Error in millimetres: forest against a constant

| Backbone | Cohort | Cases | Forest MAE (mm) | Constant MAE (mm) | Forest minus constant (95% CI) | Verdict |
| --- | --- | ---: | ---: | ---: | --- | --- |
| Baseline | Lung-DIR-QA (even cases) | 15 | 3.32 | 4.23 | -1.48 (-2.10 to -0.19) | forest better |
| Baseline | POPI / CREATIS | 5 | 4.70 | 3.60 | 1.19 (-0.37 to 2.86) | no established difference |
| Elastix | Lung-DIR-QA (even cases) | 14 | 1.10 | 1.98 | -1.11 (-1.90 to -0.62) | forest better |
| Elastix | POPI / CREATIS | 5 | 0.88 | 1.24 | -0.50 (-0.64 to -0.12) | forest better |
| uniGradICON | Lung-DIR-QA (even cases) | 15 | 0.84 | 1.50 | -0.76 (-2.06 to -0.55) | forest better |
| uniGradICON | POPI / CREATIS | 6 | 1.00 | 1.20 | -0.22 (-0.93 to -0.05) | forest better |

### Training data and feature importance

| Backbone | Training cases | Training landmarks | Spread | ICE | Residual | Jacobian | Displacement |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline | 15 | 19,472 | 0.12 | 0.37 | 0.13 | 0.25 | 0.14 |
| Elastix | 15 | 19,486 | 0.29 | 0.43 | 0.19 | 0.05 | 0.04 |
| uniGradICON | 15 | 19,486 | 0.52 | 0.21 | 0.14 | 0.09 | 0.03 |

Evaluation cases not used: Baseline popi: bh; Elastix ldq: case28; Elastix popi: bh.

<!-- END GENERATED: scripts/open_lung_learned_table.py -->

## Interpretation

* **Better registration, better spread.** Across the three backbones the spread's
  median correlation on Lung-DIR-QA rose from 0.32 to 0.61 to 0.66 as the
  registration improved. This is a pattern over three backbones, not a tested
  trend, and it is confounded: the baseline ensemble varies registration settings,
  while the elastix and uniGradICON ensembles vary the starting offset. Between
  elastix and uniGradICON, no difference in accuracy or ranking was established on the
  paired Lung-DIR-QA cases.
* **Why inverse consistency fell behind here (an explanation, not a tested
  claim).** uniGradICON is trained with a gradient inverse-consistency penalty,
  and both directions come from one network call. Its round-trip error is
  therefore kept small by training wherever the network is confident, whether or
  not it is right. With elastix, where forward and reverse are separate
  optimizations, inverse consistency matched the spread.
* **The forest's gains are small.** With elastix the forest beat the best single
  signal by about 0.05 in correlation. Its main value is that it outputs an error
  in millimetres, which a correlation cannot.

## Deviations from the protocol

None. No case job failed, so the one-rerun rule was not used.

## Limitations

* uniGradICON ran without instance optimization (it did not fit the runners), so
  its accuracy here is not its best published setting.
* The forest uses five hand-crafted features from TrueMargin's own records. It is
  in the style of Sokooti et al. but is not their model, and nothing here says
  how their model would do.
* Many comparisons were made without a multiplicity correction; read each verdict
  with its interval. POPI has at most six cases.
* All analysis is on a 2 mm grid. Lung-DIR-QA landmarks are registration-assisted.

## Not claimed

* That spread is generally better than inverse consistency; it was better with
  one backbone and not with the other two.
* That the forest would help on other anatomy, other backbones or other data.
* Any accuracy ranking of uniGradICON against its published results.

## Reproduce

```bash
python scripts/open_lung_analyze.py results/open_lung_unigradicon/cases --out /tmp/summary.json
python scripts/open_lung_report.py results/open_lung_unigradicon/summary.json \
  --doc docs/open_lung_learned_result.md --backbone uniGradICON \
  --compare results/open_lung_unigradicon/compare_baseline.json --names baseline unigradicon \
  --extra-compare results/open_lung_unigradicon/compare_elastix.json elastix unigradicon \
  --figure docs/figures/open_lung_unigradicon_case_rho.png --check
python scripts/open_lung_learned_table.py results/open_lung_learned --check
```
