# Abdomen and liver: result

**Result.** On a new body region, in a test fixed before the data were opened,
disagreement between nine elastix registrations again pointed to where the
alignment was wrong. On abdominal CT its median within-case correlation with
landmark error was 0.67 (95% interval 0.61 to 0.76), positive in 25 of 27
cases. On liver CT it was 0.46 (0.31 to 0.56), positive under all three readings
of the landmark files. A model trained only on lung beat disagreement alone on
both organs. An error radius fitted on lung did not transfer to abdomen.

Protocols, all merged before the results existed:
[abdomen_liver_elastix_protocol.md](abdomen_liver_elastix_protocol.md),
[error_predictor_v2_protocol.md](error_predictor_v2_protocol.md),
[closure_test_protocol.md](closure_test_protocol.md),
[learned_vs_constant_protocol.md](learned_vs_constant_protocol.md).
Run 49440826587, attempt 1; records in
[`results/abdomen_liver_elastix`](../results/abdomen_liver_elastix).

## Data and what ran

* Abdominal-DIR-QA (Zenodo 14362785, 30 pairs) and Liver-DIR-QA (Zenodo
  13738577, 40 pairs), registration-assisted landmarks.
* The elastix lung settings, unchanged, as the protocol requires. They are not
  tuned for abdomen: the median per-case mean landmark error after
  registration was 11.9 mm on abdomen (20.6 mm before) and 6.3 mm on liver
  (24.8 mm before). This is a test on hard alignments, not clinical-quality ones.
* 12 of 140 registration jobs were stopped when the cloud machine shut down
  (abdomen cases 21, 22, 26; liver cases 7, 25, 27, both directions). As the
  protocol requires, they are counted as not assessable, not rerun with other
  settings. A rerun with the same settings (attempt 2) was started after
  attempt 1 finished; if it completes, its records will be reported as an
  update next to these, not in place of them.

## 1. Ranking (primary)

| Cohort, reading | Cases | Median rho [95% CI] | Positive cases | Sign test p | nAURC |
| --- | ---: | --- | ---: | ---: | ---: |
| Abdomen, primary | 27 | **0.67 [0.61, 0.76]** | 25 | 3e-6 | 0.27 |
| Liver, primary | 37 | 0.46 [0.31, 0.56] | 31 | 2e-5 | 0.47 |
| Liver, one-based | 37 | 0.45 [0.30, 0.55] | 30 | 1e-4 | 0.48 |
| Liver, z one-based | 37 | 0.46 [0.34, 0.58] | 30 | 1e-4 | 0.47 |

Both pre-set claims are met: "the spread ranks error on abdominal CT" (interval
above zero, p < 0.05), and on liver under all three readings.

Disagreement minus each simpler signal (median paired difference in rho):

| Comparator | Abdomen | Liver (primary) |
| --- | --- | --- |
| Round trip (ICE) | +0.01 [−0.13, +0.09], no difference | −0.01 [−0.07, +0.07], no difference |
| Image residual | +0.12 [+0.07, +0.31], better | +0.22 [+0.04, +0.27], better |
| Jacobian deviation | +0.21 [+0.15, +0.27], better | +0.13 [+0.08, +0.29], better |
| Displacement | +0.35 [+0.18, +0.49], better | +0.14 [+0.03, +0.25], better |

As on lung, the round-trip check ranked about as well as disagreement.

## 2. Lung-fitted radius on abdomen and liver

Fitted on the 29 elastix Lung-DIR-QA cases; 90% level (primary).

| Signal | Abdomen mean case coverage [95% CI] | Min case | Median radius | Liver (primary) | Min case | Median radius |
| --- | --- | ---: | ---: | --- | ---: | ---: |
| Disagreement | **0.79 [0.70, 0.86]** | 0.18 | 17.8 mm | 0.90 [0.82, 0.96] | 0.25 | 17.0 mm |
| Constant | 0.69 [0.58, 0.81] | 0.08 | 19.3 mm | 0.88 [0.79, 0.96] | 0.00 | 19.3 mm |
| Round trip | 0.95 [0.93, 0.97] | 0.82 | 44.4 mm | 0.99 [0.98, 0.99] | 0.89 | 41.6 mm |
| Displacement | 0.84 [0.75, 0.91] | 0.16 | 25.2 mm | 0.93 [0.85, 0.98] | 0.00 | 29.2 mm |

Verdict under the protocol: the lung-fitted disagreement radius **under-covers
on abdomen** (interval below 0.90, gap about 11 points) and **transfers on
liver** (interval contains 0.90 under all three readings). It still covered
more than a lung-fitted constant radius did. The round-trip radius covers, but
at more than twice the width.

## 3. Trained error model, lung to abdomen and liver (error predictor v2)

Trained on lung only (Lung-DIR-QA and POPI). Primary: per-case rho of the
model minus disagreement's rho.

| Cohort | v2 minus disagreement [95% CI] | Better cases | v2 minus ICE | v2 minus v1 |
| --- | --- | ---: | --- | --- |
| Abdomen | **+0.05 [+0.02, +0.09]**, better | 20 of 27 | +0.04 [−0.02, +0.08] | −0.01 [−0.02, +0.01] |
| Liver, primary | **+0.12 [+0.03, +0.19]**, better | 26 of 37 | +0.08 [+0.03, +0.13] | +0.06 [−0.00, +0.09] |

It held under both liver sensitivity readings (+0.14 and +0.14). Its
millimetre estimates beat a constant guess (abdomen −3.8 mm mean absolute
error, liver −2.0 mm) but were less accurate than v1's (abdomen 6.6 vs 5.3 mm).
This turns the lung result (a trained model not established better than
disagreement) into a pre-registered win on two new organs.

## 4. Closure test (Baarda-style)

| Cohort | Flagged / unflagged median error | Flagged worse cases | Case flag share vs case error |
| --- | --- | ---: | --- |
| Abdomen | **1.84× [1.33, 3.28]** | 19 of 20 | rho 0.45 [0.02, 0.80] |
| Liver, primary | 1.24× [1.01, 1.81] | 15 of 21 | 0.14 [−0.21, 0.44], none |

On liver the flagged-worse result did not hold under the two sensitivity
readings (intervals include no difference). At case level, the median round-trip
error predicted case error better than the flag share on both organs (abdomen
0.72, liver 0.44), as on lung, so the closure test stays a landmark-level check.

## 5. Sharper than a constant at matched coverage

Each bar calibrated leaving one case out, pooled coverage about 90%.

| Cohort | Grouped / constant mean radius [95% CI] | Narrower cases | Pooled coverage grouped / constant |
| --- | --- | ---: | --- |
| Abdomen | **0.75 [0.60, 0.84]**, sharper | 22 of 27 | 89.7% / 89.4% |
| Liver, primary | 0.98 [0.87, 1.11], no gain | 19 of 37 | 89.8% / 90.0% |

Secondary: no difference in coverage of the worst fifth of landmarks or in
case-to-case coverage spread on either organ. (In the result file the
"verdict" label of the paired width entries reads `grouped_better` for any bar
that is narrower than the constant, including the scaled bar.)

## What it does not show

* The registrations were poor by clinical standards (lung settings on abdomen).
  Ranking on hard cases is not ranking on good ones.
* Landmarks were placed with registration help; agreement with them is
  agreement with that pipeline.
* 6 of 70 cases were lost to cloud machine shutdowns; they are counted, not
  dropped silently.
* Liver landmark convention is unconfirmed; every liver result is shown under
  all three readings, and only conclusions that hold under all three are drawn.
* Landmark error is not a clinical outcome.

## Update: the lost cases (15 December 2026)

Added after an independent review; the results above are unchanged.

The same-settings rerun (attempt 2) failed again on the same cases: abdomen
21, 22 and 26 and liver 7 and 27, both directions, with GitHub's "hosted
runner lost communication" error, which it gives when a job starves the
machine of memory or CPU (liver 25 was still running when this was written).
In attempt 1 both directions of every lost case failed too. So these losses
are tied to the cases, most likely memory on large images as in the lung
elastix study, not random machine shutdowns as written above. The cases left
out may differ from the rest (for example larger scans), so the results above
hold for the cases that could be registered on a standard runner. They stay
`target_incomplete` under the protocol and are not rerun with other settings.

## Note on section 5 (15 December 2026)

Added after an independent review; numbers from
[`abdomen_liver.json`](../results/learned_vs_constant/abdomen_liver.json),
reported there but not in the table above. The grouped bar is narrower on
average, not in the widest cases: on abdomen its 90th-percentile radius was
1.18 times the constant bar's (interval 0.80 to 1.41), no established
difference.
