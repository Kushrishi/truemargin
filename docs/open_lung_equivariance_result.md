# Open lung-CT landmark result: transformation-equivariance ensembles

**Status: complete under the [frozen protocol](open_lung_equivariance_protocol.md).**
Run 49618273733, attempt 1, commit `841a4fb`; records in
`results/open_lung_equivariance/` (per arm: `cases/`, `summary.json`,
`compare_offset9.json`; and `compare_bspline_translation.json`). All 72 jobs
finished; every case is complete in both arms (30 Lung-DIR-QA, 6 POPI).

The method under test is Tian, Hu and Iglesias (NeurIPS 2026, arXiv
2509.23355): perturb the moving image with a random transform, register, map
the result back, and use the spread over members as the error bar. It is the
closest published rival that uses no training. Their paper scores it on
synthetic deformations and reference registrations, not on expert-checked
landmarks. Here both of its families run on uniGradICON with 50 members,
against our nine-member offset ensemble on the same network.

## Summary

* **The paper's main family (B-spline) does not rank error better than our
  offset ensemble.** Median within-case Spearman on Lung-DIR-QA: 0.61 against
  0.66; paired difference -0.07 (-0.11 to 0.00), better in 10 of 30 cases, no
  established difference. Its mean field is also less accurate: median case
  mean error 4.25 mm against 2.45 mm, worse in all 30 cases (difference 1.54 mm,
  1.31 to 1.75). On POPI ranking is level (0.48 against 0.47).
* **Its translation family ranks error a little better than our offset
  ensemble.** Spearman 0.70 against 0.66; paired difference +0.035 (0.027 to
  0.044), better in 27 of 30 cases; accuracy unchanged (2.46 against 2.45 mm).
  On POPI: 0.55 against 0.47, better in all 6 (descriptive). This arm differs
  from ours in member count (50 against 9) and range (about 2 to 5 mm against
  ±2 mm), and the protocol cannot separate the two.
* **Translation beats B-spline** on ranking (-0.10, -0.12 to -0.05 for
  B-spline minus translation) and on accuracy.

## Rank

On expert-checked lung landmarks with the same network, ordered by median
within-case Spearman: Tian et al. translation (0.70), our offset ensemble
(0.66), Tian et al. B-spline (0.61). The first gap is established; the second
is not. The family the paper recommends ranks last of the three and makes the
registration worse.

## What this does not show

* Whether 50 offset members would close the 0.035 gap. That is the next check:
  it needs a new frozen protocol, since our offset ensemble stays at nine.
* The affine families of the paper (not run, cost).
* Other networks or elastix: the paper's method needs a network fast enough
  for 50 members.
