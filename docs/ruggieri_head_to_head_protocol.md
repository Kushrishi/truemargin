# Head-to-head with Ruggieri et al. 2026 on our cases: protocol

**Status: frozen before any sigma_h value on our cases was computed**, with
`src/truemargin/ruggieri_sigma.py`, `scripts/ruggieri_head_to_head.py`, their
tests and `.github/workflows/ruggieri-head-to-head.yml`. The only run of the
compare code before freezing used the spread itself in place of sigma_h, to
check the code path. That run did show our own arms' values on Lung-DIR-QA
(spread, ICE and constant), which were already public in
`docs/open_lung_calibration_result.md` in another form. In the 10 mm regime
the calibrated constant had the lowest LECE (0.22 mm, spread 0.66 mm, ICE
1.92 mm): with one value everywhere, every landmark falls in one bin and LECE
measures only the overall scale. That is why the constant arm is in the
table and why ranking is reported next to LECE.

## Why

Ruggieri, Bianchi, Naccarato and Ruggieri (Phys. Med. Biol. 71(22):225018,
2026, doi 10.1088/1361-6560/aec10c) is the closest published error bar for
deformable registration: a closed-form map from the images and the field, with
one scalar fitted to landmark error, scored by LECE on Lung-DIR-QA,
Abdominal-DIR-QA, Liver-DIR-QA and one more set. Our earlier comparison with
their published numbers used different registrations, so it could not rank the
two. Their code is public (github.com/ruruggi/dir-uncertainty, tag v1.0.0,
commit 796f2f6, Apache 2.0). This test puts both error bars on the same
registrations, the same landmarks and the same metric.

## Their error bar, reimplemented

`truemargin.ruggieri_sigma.sigma_h` follows their `sigma_body_local`
(`scripts/C04_sigma_h/conventions_check.py`, the paper's Algorithm 1 on the
body only):

* body = largest connected region above -500 HU, holes filled slice by slice;
  outside the body the field takes the value of the nearest body voxel and the
  images are set to -1000 HU;
* residual = MIND-SSC distance (radius 1, dilation 2) between the fixed image
  and the moving image warped by the field (trilinear, zero outside);
* R = clip(1 - residual x minmax(|grad moving|), 0, 1), with the min and max
  taken over the moving body;
* J = |det(Jacobian) - 1|, clipped at its 95th percentile in the body;
* sigma_h = 0.7 minmax(R) + 0.3 minmax(J) over the body, 0 outside.

The signs are theirs: the residual term is lower where the warped image
disagrees at edges. We do not change it. Their code was read, not run, so the
reimplementation is checked by unit tests of each term (range, zero outside the
body, Jacobian of a zero and a linear field, the sign of each term, the
calibration recovering a known scale), not by matching their output.

Arrays are (z, y, x). Our field is stored with x, y, z components on a grid
with x, y, z spacing; both are reversed before the call. Our mean field maps a
fixed point to its moving position (point + u), the same sense as theirs.

## Same registrations, same landmarks

* Field: the forward mean field of the frozen nine-member elastix ensemble
  (Par0049, 2 mm grid) saved by the lung run 49253592803 and the abdomen and
  liver run 49440826587. No new registration is run.
* Cases: every case whose record in `results/open_lung_elastix/cases` or
  `results/abdomen_liver_elastix/cases` is complete. Lung-DIR-QA is primary;
  POPI, abdomen and liver are secondary.
* Landmarks: the scored landmarks of each record, in record order. The script
  rebuilds the case with the unchanged preparation code, recomputes landmark
  error, and stops if any differs from the record by 1e-4 mm or more.
* sigma_h is sampled at the landmark with the same trilinear sampler as the
  other signals.

## Arms

Each arm is turned into millimetres in the same way, theirs: one scalar c per
arm, chosen to minimise LECE on the training cases (grid of 200 values from
0.05 to 200, geometric, then 80 values around the best).

* **sigma_h**: theirs, as above.
* **spread**: our ensemble spread at the landmark (`spread_mm`).
* **ICE**: our inverse-consistency error (`ice_mm`).
* **constant**: 1 everywhere (the floor any error bar must beat).

A landmark is used only if every arm and the error are finite there, so all
arms are scored on the same landmarks.

## Metric and calibration split

LECE as Smolders et al. 2023, eq. 9, as in their `lece.py`: bins of 0.25 mm on
the calibrated sigma up to its 99.9th percentile, sum over bins of
(bin share) x |RMS error in bin - mean sigma in bin|.

c is fitted out of fold: 5 folds over cases (the partition of scikit-learn
`KFold(5, shuffle=True, random_state=42)`, written out so it runs without
scikit-learn; a test checks they match). Each case's calibrated values come
from the c fitted on the other four folds.

## Outcomes

* **Primary:** Lung-DIR-QA, primary reading, landmarks with error at most
  10 mm (their convergence regime). Difference in pooled out-of-fold LECE,
  spread minus sigma_h, with a 95% case bootstrap interval (2,000 resamples of
  cases, seed 20261216; calibrated values held fixed).
  * Interval below 0: **spread has lower LECE** (TrueMargin ranks above).
  * Interval above 0: **sigma_h has lower LECE** (TrueMargin ranks below).
  * Otherwise: no established difference.
* Secondary, same rule: ICE minus sigma_h; all landmarks instead of the 10 mm
  regime; POPI, abdomen and liver. On liver a conclusion is drawn only if it
  holds under all three landmark readings.
* An error bar that does not have lower LECE than the constant arm in a cohort
  is reported as **not better than a constant on LECE** there, whatever its
  rank against the other arm.
* Reported: each arm's pooled out-of-fold LECE, mean of the five test-fold
  LECEs (closer to how they report), and median within-case Spearman rho with
  error; the rank of the four arms by pooled LECE in each cohort.

## What this does not test

* Their paper's numbers: they used their own registrations at native
  resolution. This ranks the two error bars on our registrations only.
* Their other variants (other similarity metrics, the global variant, other
  weights): only the body-local sigma with the paper's defaults.
* Our conformal radius (M6) at matched coverage: LECE is their metric, so both
  arms are calibrated their way.

## After the run

Write `docs/ruggieri_head_to_head_result.md` with every outcome above, the rank
stated plainly, and update the trust claim that cites Ruggieri et al.
