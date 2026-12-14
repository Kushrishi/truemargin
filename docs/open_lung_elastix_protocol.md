# Open lung-CT landmark protocol: elastix backbone

**Status: frozen before any landmark error was computed with this backbone.** This
file, `src/truemargin/elastix_backbone.py`, `scripts/open_lung_elastix_case.py`,
`scripts/open_lung_backbone_compare.py`, their tests and the workflow
`.github/workflows/open-lung-elastix-study.yml` are merged before the workflow is
run. The git history records the order. Any later change to a frozen choice is a
deviation and is reported as one, next to the result it affects.

## Why this study

The baseline study ([protocol](open_lung_landmark_protocol.md)) runs TrueMargin's
frozen nine-member SimpleITK estimator (mesh 3, 15 iterations) on real lung CT. Its
registrations are coarse: on the cases seen so far the median of the case mean
landmark errors after registration was about 7 mm, with a range of about 2 to
30 mm. Published lung registration methods report landmark errors of about 1 to
2 mm on DIR-Lab 4DCT. A spread signal that ranks the error of a weak registration
may not rank the error of a strong one, where the errors are smaller and come from
different causes. This study asks the same question with a stronger, published
backbone.

> With published elastix lung settings and an initial-offset ensemble, is the
> backbone more accurate on the same landmarks, and does its spread still rank
> its own landmark error, compared with the baseline?

**The baseline is not changed.** Its protocol, code, records (`results/open_lung/`)
and result document stay as they are. This study writes to
`results/open_lung_elastix/`.

## What was looked at before freezing

* The baseline study's results on 33 of 36 cases (reported in the baseline result
  document). They motivated this study; they do not enter any choice below except
  the decision to try a stronger backbone at all.
* One runtime probe on GitHub Actions (POPI `bl`, 2 mm grid, two registrations
  with the file below, random seeds 1 and 2, 4 threads): about 890 s and 875 s per
  registration, mean displacement magnitude over the grid about 1.9 mm. No
  landmark was read in the probe.
* A synthetic check (`tests/test_open_lung_elastix.py`): on a smooth random
  texture moved by (3, −2, 1) mm, a light two-level elastix B-spline setting
  recovers the shift within 0.15 mm, with and without an initial offset.

## Data, grid, landmarks and exclusions

Unchanged from the baseline protocol: the same 36 cases (POPI 6, Lung-DIR-QA 30),
the same public downloads and hashes, the same 2 mm analysis grid on the fixed
lattice, the same pre-alignment (identity for POPI, geometric-centre translation
for Lung-DIR-QA), the same fill value, the same landmark readings (Lung-DIR-QA
primary and sensitivity), and the same exclusion of landmarks outside the grid.
The code path is shared: `open_lung_elastix_case.py` calls `prepare_case` and
`score_case` from `open_lung_run_case.py`.

## Frozen backbone

* **Settings.** ElastixModelZoo `models/Par0049/Par0049_stdT-advanced.txt` at
  commit `da9f08f35ca3ff8cd6603559f8cc793ee6f91728`, SHA-256
  `354a924e9d8d0ce1e0da8b5e75142695a5b215407671b6cd1b6d38394e602e26`. The zoo
  lists it for Sokooti et al., "Accuracy Estimation for Medical Image
  Registration Using Regression Forests" (MICCAI 2016), applied to SPREAD,
  DIR-Lab 4DCT and DIR-Lab COPDgene. In brief: B-spline transform, advanced
  normalized correlation, adaptive stochastic gradient descent, 6 resolutions,
  1,000 iterations per resolution, final control-point spacing 5 mm, 2,000 random
  samples per iteration. The workflow downloads the file and stops if its hash
  differs.
* **Only one entry is changed by the code:** `RandomSeed` (per member, below). The
  code also sets `WriteResultImage "false"`, which the file already sets. elastix runs with 4 threads. No lung mask is used
  (the file does not refer to one). Nothing is tuned on any landmark.
* **Software.** `itk-elastix==0.25.4`, `SimpleITK==2.5.6`, the numeric pins in
  `requirements-m6.txt`, Python 3.12.14, GitHub-hosted `ubuntu-latest` runners.

## Frozen ensemble and signals

* **Members.** Nine, to match the baseline ensemble size. Member `k` (0 to 8)
  starts from a translation offset `d_k` drawn once with
  `numpy.random.default_rng(20261214).uniform(-2, 2, size=(9, 3))` (millimetres,
  x/y/z) and uses elastix `RandomSeed` `1000 + k`. The offset is applied by setting
  the moving image's origin to `d_k`; the member's displacement is the elastix
  deformation field minus `d_k`. The idea follows the random-initialization
  ensemble behind Sokooti et al.'s `stdT` feature; the exact number and range of
  perturbations in that paper were not checked, and this ensemble is not claimed
  to reproduce it.
* **Mean field and spread.** The baseline formula (`ensemble.summarize_fields`,
  applied blockwise in float32): mean displacement, and spread
  `sqrt(sum over components of the member variance / 3)`.
* **Member rule.** The baseline rule (`ensemble.validate_member_field`). A case is
  complete only when all nine members are valid in the forward direction. ICE uses
  the reverse ensemble; if the reverse ensemble is incomplete, ICE is not
  assessable for that case, as in the baseline.
* **Comparators.** Unchanged: ICE, image residual, Jacobian deviation and
  displacement magnitude, computed from this backbone's mean fields.

## Analysis

1. **Within this study.** `scripts/open_lung_analyze.py`, unchanged, on the
   elastix records: per cohort, the frozen primary analysis (per-case Spearman of
   spread against error, median with case bootstrap interval, sign test, AURC,
   blind spots), the comparator verdicts, the Lung-DIR-QA sensitivity reading, the
   accuracy context and the split conformal secondary analysis.
2. **Against the baseline** (`scripts/open_lung_backbone_compare.py`), per cohort,
   over cases complete in both studies, primary reading:
   * **Accuracy:** per-case mean landmark error, elastix minus baseline.
   * **Ranking:** per-case Spearman rho of each backbone's spread against its own
     error, elastix minus baseline.

   Each reports the median paired difference, its case bootstrap 95% interval
   (10,000 replicates, seed 20261213), the number of cases where elastix is better
   and a two-sided sign test. The verdict reads only the interval: below zero (for
   error) or above zero (for rho) favours elastix, the reverse favours the
   baseline, and an interval that contains zero is "no established difference".
   A paired case whose rho is undefined in either study is left out of the
   ranking comparison and listed.

   The baseline records must be on the commit the workflow runs from. The study is
   dispatched only after the baseline results are merged, and the workflow fails
   if the comparison could not be made.

## What will be claimed, and what will not

* "The elastix backbone is more accurate on cohort X" only if the accuracy
  interval for X lies below zero. Same form for the reverse and for ranking.
* A ranking result is about each backbone's spread against its own error. It does
  not say the elastix spread would rank the baseline's error, or the reverse.
* The 2 mm analysis grid limits accuracy for both backbones. The study does not
  claim to match published DIR-Lab accuracy, which uses full-resolution images;
  it reports the errors it measures.
* Lung-DIR-QA landmarks come from a registration-assisted pipeline. Agreement with
  them is agreement with that pipeline, not with manual annotation.
* Nothing here is compared with Sokooti et al.'s regression-forest error
  predictions; that would need their trained model and features.

## Execution

Runtime: the probe took about 15 minutes per registration on POPI `bl`
(250 × 250 × 141 grid), so one direction of nine members takes about 2.3 hours
there. The largest grid (Lung-DIR-QA `case28`, 250 × 250 × 229, 1.6 times the
voxels) was not timed; scaled by voxel count it would take about 3.7 hours, under
the 355-minute limit.

Started by hand with `workflow_dispatch` on
`.github/workflows/open-lung-elastix-study.yml` with `cases=all`. Each
(case, direction) job runs on its own runner with a 355-minute limit; each case is
then scored in its own job; the last job runs both analyses and pushes the records
to a branch `open-lung-elastix-results-<run id>-<attempt>` for a pull request.

**One rerun rule.** A (case, direction) job that fails for an infrastructure
reason (runner lost, download failure, time limit) may be run once more with the
same commit and settings, using "re-run failed jobs" on the same workflow run so
that the other direction's fields and all other cases are kept. A second failure is final, and the case is reported as
not assessable. Every rerun is listed in the result document.
