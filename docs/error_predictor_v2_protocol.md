# Error predictor v2: protocol

**Status: frozen before any abdomen or liver landmark error was seen.** This
file, `scripts/error_predictor_v2.py`, its test and
`results/error_predictor_v2/development.json` are merged before the abdomen and
liver records (`abdomen_liver_elastix_protocol.md`) are opened. At the time of
writing that study's run (49440826587) was still going and its results branch
did not exist.

## What changes from version 1

Version 1 (`open_lung_learned_predictor.py`, learned study) is a regression
forest on five raw per-landmark signals: spread, inverse-consistency error,
image residual, Jacobian deviation and displacement. Version 2 keeps the same
forest settings and target (`log1p` of landmark error) and changes only the
features, 20 instead of 5:

* each signal on a log scale (`log1p`);
* its percentile within the case;
* its distance from the case median, on the log scale;
* the case medians themselves.

The idea: a landmark's error depends on how unusual it is within its own scan
and on how hard the scan is overall. Raw values mix the two.

## Development (lung only, now fixed)

Five-fold case-grouped cross-validation on the elastix Lung-DIR-QA records
(folds `ldq[i::5]`, POPI always in training), both versions refitted per fold
(`development.json`). Per-case Spearman rho against landmark error, median over
29 cases:

| | v2 | v1 | spread | ICE |
|---|---|---|---|---|
| rho | 0.736 | 0.725 | 0.612 | 0.673 |
| mean abs error of predicted error (mm) | 1.79 | 1.91 | | |

v2 minus v1: +0.009 [0.003, 0.019], better in 23 of 29 cases. v2 minus spread:
+0.070 [0.038, 0.103]. Three feature sets and two model types were tried on these
folds (raw, raw plus percentiles, full; random forest and gradient boosting) and
two other targets (within-case percentile, a blend); the full feature set with
the unchanged forest was best or tied, so it was chosen. These numbers are
development evidence and are not claimed as a test.

## Test (abdomen and liver)

* **Training:** every complete elastix lung record (Lung-DIR-QA and POPI,
  primary reading); both versions refitted on the same data, seed 20261215.
* **Test cases:** every complete record of the abdomen and liver elastix study.
  Abdomen: primary reading. Liver: primary reading for the outcomes below, the
  two sensitivity readings reported next to it.
* **Primary outcome**, per cohort: per-case rho of v2's prediction minus the
  spread's rho; median paired difference with the frozen case bootstrap. A
  verdict is claimed only when the interval excludes zero.
* **Secondary:** v2 minus ICE, v2 minus v1 (rho), v2's mean absolute error minus
  a constant prediction (the training median).
* Reported whatever the result. A lung-trained model may not transfer to other
  organs; that is what this tests.

Command: `python scripts/error_predictor_v2.py transfer --lung
results/open_lung_elastix/cases --target results/abdomen_liver_elastix/cases
--out results/error_predictor_v2/abdomen_liver.json`.
