# Open lung-CT landmark protocol: equivariance uncertainty

**Status: frozen before any landmark error was computed with this method.** This
file, `src/truemargin/equivariance.py`, `scripts/open_lung_equivariance_case.py`,
their tests (`tests/test_open_lung_equivariance.py`) and the workflow
`.github/workflows/open-lung-equivariance-study.yml` are merged before the
workflow is run. Any later change to a frozen choice is a deviation and is
reported next to the result it affects.

## Why this study

The closest published method to TrueMargin's question is Tian, Hu and Iglesias,
"Uncertainty Estimation for Pretrained Medical Image Registration Models via
Transformation Equivariance" (NeurIPS 2026; arXiv 2509.23355, read through the
v2 HTML). It perturbs the moving image with known transforms, registers each
perturbed pair with the same pretrained network, maps every prediction back to
the original frame, and uses the spread as uncertainty. Its evaluation uses
simulated or ANTs-derived ground truth (per-case Spearman about 0.5 on brain and
0.47 on one abdomen case). It reports no evaluation on expert-checked landmarks, and no code
was found.

This study runs that method, with its published settings, on the network and the
expert-checked landmarks of the [learned study](open_lung_learned_protocol.md), and asks:

1. Does the published method rank uniGradICON's own landmark error better than
   the nine-member offset ensemble already reported for the same network?
2. Does the nonlinear (B-spline) perturbation add anything over translations?

The earlier protocols, code, records and results are not changed. This study
writes to `results/open_lung_equivariance/`.

## What was looked at before freezing

* The learned study's results for the nine-member offset ensemble
  (`results/open_lung_unigradicon/`): the comparator's per-case ranking is
  known. Both new arms are blind.
* The method's settings in the paper's Appendix C.1 (above).
* Synthetic arrays only: perturbation ranges, the image and field conventions
  (tests), and the cost of one perturbation on a 229 × 250 × 250 grid (about
  12 s of CPU and 1.6 GB besides the registration). No landmark was read.

## Method

* **Network, call, intensities, grid, landmarks and scoring** are the learned
  study's, unchanged: `unigradicon==1.0.6` with the checked weights, no instance
  optimisation, the frozen Hounsfield rule, `prepare_case`, `score_case`,
  `open_lung_analyze.py`.
* **Arms** (`truemargin.equivariance`), each with **N = 50** members, settings
  as published, in voxels of the 2 mm analysis grid:
  * `translation`: per-axis translation `~ U(−1%, +1%)` of the grid size.
  * `bspline`: control points every 10 voxels, each component `~ U(−12.5,
    12.5)` voxels, cubic B-spline with the control values as coefficients.
  Member `k` of arm `a` uses `default_rng([20261216, a, k])`.
* **Perturbation and mapping back.** With `tau(p) = p + v(p)`, the perturbed
  moving image is `moving(tau(p))` (linear interpolation, nearest at the
  border). The network's forward map `phi` is mapped back as
  `g(x) − x = (phi(x) − x) + v(phi(x))`. A translation by `d` in the earlier
  ensemble is `v = −d`, and the tests check the two conventions agree.
* **Uncertainty.** The baseline mean field and spread formula, unchanged:
  `sigma = sqrt(tr S / 3)` with `1/N` normalisation, a constant multiple of the
  paper's `u = sqrt(tr S)`, so every rank result is the same.
* **Member rule.** The baseline member rule; a case is complete only if all 50
  members pass. Fields are stored on disk and summarised blockwise.
* **Forward only.** The paper's method uses one direction, so the reverse
  direction is not run and the records have no inverse-consistency values.

## Outcomes

All on the primary landmark reading, with `open_lung_backbone_compare.py`
(per-case Spearman rho of each arm's spread against its own landmark error, and
per-case mean error; median paired difference, case-bootstrap 95% interval as
frozen there, sign test).

* **Primary:** Lung-DIR-QA ranking, `bspline` minus the offset ensemble.
* **Secondary:** Lung-DIR-QA ranking, `translation` minus the offset ensemble,
  and `bspline` minus `translation`; accuracy (mean error) differences for the
  same pairs; the frozen per-study analysis of each arm.
* **POPI** is reported for every comparison and read as descriptive (6 cases).

A verdict is claimed only when its interval excludes zero. A result in either
direction is reported. If an arm does not beat the offset ensemble, the report
says that the published method did not improve ranking on expert-checked landmarks in
this setting.

## Known limits, fixed now

* The paper's affine families (shear `U(−0.02, 0.02)`, scale `U(0.9, 1.1)`) are
  not run: two arms already cost about 72 runner-hours.
* Settings are in voxels of TrueMargin's 2 mm grid, which the paper does not
  define for this network's input. The B-spline setting moves points by up to
  about 25 mm and can fold; it is run as published, not tuned.
* The offset ensemble uses ±2 mm offsets on nine members; the translation arm
  uses up to about 1% of the grid (2 to 5 mm) on 50 members. A difference
  between them mixes range and member count.

## Run

Dispatch `open-lung-equivariance-study.yml` with `cases=all` and
`arms=translation,bspline` after merge. Records go to the branch
`open-lung-equivariance-results-<run>-<attempt>`; the result document is
written from those files only.
