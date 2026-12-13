# Open lung-CT landmark protocol

**Status: frozen before any landmark error was computed.** This file, the scoring
code (`src/truemargin/open_lung.py`, `scripts/open_lung_run_case.py`,
`scripts/open_lung_analyze.py`) and their tests are merged before the study
workflow (`.github/workflows/open-lung-landmark-study.yml`) is run. The git history
records the order. Any later change to a frozen choice is a deviation and is
reported as one, next to the result it affects.

## Why this study

TrueMargin's completed studies use synthetic deformations of prostate MRI. The
missing step, named in the [technical report](technical_report.md) and the
[earlier external protocol](external_lung_validation_protocol.md), is a test against
real anatomical correspondences annotated by people or by a validated
semi-automatic pipeline. The earlier plan used Learn2Reg LungCT and then DIR-Lab;
both stopped on access (Learn2Reg test landmarks not obtainable; DIR-Lab behind a
request form). This protocol uses two lung-CT landmark datasets that can be
downloaded without a request, so the step can be done now.

The question is unchanged:

> Does the unchanged nine-member registration-hyperparameter ensemble produce local
> spread that ranks true landmark registration error on real lung CT, and does it
> do better than simpler signals?

## Data

| Cohort | Source | Cases | Landmarks | Pair | Access |
| --- | --- | ---: | --- | --- | --- |
| `popi` | POPI / CREATIS DIR validation data (Léon Bérard Cancer Center & CREATIS) | 6 | about 100 per case (100 to 113), inhale and exhale | 4DCT phase 50 (exhale) fixed, phase 00 (inhale) moving | Open download; cite Vandemeulebroucke et al., Med Phys 38(1):166–178, 2011 |
| `ldq` | Lung-DIR-QA (Criscuolo et al., Med Phys 2024, [doi:10.1002/mp.17026](https://doi.org/10.1002/mp.17026)); Zenodo [10.5281/zenodo.8200423](https://doi.org/10.5281/zenodo.8200423) | 30 | 593 to 2,135 per case; 37,873 in total (dataset data sheet) | `image1` fixed, `image2` moving (breath-hold pairs from EMPIRE10, TCGA-LUAD/LUSC and one clinical source) | CC BY 4.0 |

POPI case identifiers: `bl ng dx gt mm2 bh`. Lung-DIR-QA identifiers: `case1` to
`case30`. All cases are analysed; none is chosen or dropped by result.

Landmark origin differs. POPI landmarks were placed with the semi-automatic tool of
Murphy et al. (2011). Lung-DIR-QA landmarks are vessel
bifurcations detected automatically on one image and projected to the other with a
registration-assisted pipeline (dataset README); they are dense but their own error
is not zero. Results are therefore reported per cohort and never pooled.

Neither dataset is stored in this repository. The workflow downloads each case on a
GitHub-hosted runner and records SHA-256 hashes of every file read.

### Coordinate conventions (fixed before outcomes)

* **POPI.** Images are MetaImage files with identity direction. Landmark files hold
  three numbers per row; the dataset page states landmarks are in the MHD
  coordinate system, so rows are read as physical x/y/z millimetres.
* **Lung-DIR-QA.** NIfTI files carry no orientation (qform and sform codes are 0);
  SimpleITK reads them with zero origin, identity direction and the header voxel
  size. The `.mat` copy of each case stores MATLAB (one-based) landmark indices. On
  case 3 the `.mat` voxel array equals the NIfTI voxel array with its first two
  axes swapped and both reversed, and the `nii-txt` landmark rows equal
  `(I − c, J − r, s)` for `.mat` rows `(r, c, s)` and NIfTI sizes `I, J` (exact,
  all 1,284 rows, fixed image). Taking the `.mat` indices as one-based, the
  zero-based NIfTI index of a `nii-txt` row `(x, y, z)` is `(x, y, z − 1)`. This
  is the primary reading. Because the one-based assumption is not stated by the
  dataset, a **sensitivity reading** treats all three `nii-txt` columns as
  zero-based. Both readings use the same fields; the difference moves both
  landmarks of a pair by one slice (0.63 to 1 mm).

What was looked at before freezing: file listings, image headers, landmark row
counts and column counts, landmark-row formats with every digit masked, whether
detection-image rows are integers, the case-3 `.mat`/`nii-txt` relation above,
and the run time of one registration member on POPI case `bl` with no landmark
read. No registration error, signal value or landmark-level outcome was computed.

## Preprocessing

1. The **analysis grid** is a 2 mm isotropic grid with identity direction whose
   first voxel centre is the fixed image's first voxel centre and which stays
   inside the fixed image's voxel lattice. A finer grid was not chosen because one
   member took 481 s on the largest POPI case at 2 mm (250 × 250 × 141), so 18
   members per case is about 2.4 h on a 4-core runner; native resolution was not
   affordable.
2. **Pre-alignment, landmark-free.** POPI phases share one scanner frame, so the
   pre-alignment is the identity. Lung-DIR-QA scans have unrelated frames, so the
   moving image is translated so that its geometric centre (centre of its voxel
   lattice) meets the fixed image's. No rigid or affine registration is added: the
   frozen estimator is evaluated as it is.
3. Both images are resampled onto the grid with linear interpolation; points outside
   an image take that image's minimum intensity.

## Frozen estimator

`truemargin.hyperparameter.run_hyperparameter_ensemble`, unchanged: 3-D B-spline,
mesh 3, 15 LBFGSB iterations, no centring, Mattes mutual information with 32, 50
or 64 bins crossed with gradient tolerance 1e-4, 1e-5 or 1e-6. All nine members
must be valid for a case to be target-complete; the member validity rule is the
existing one with the grid diagonal as the bound. Spread is the existing RMS
convention. The reverse ensemble (moving and fixed swapped) feeds ICE.

## Outcome and signals

For each fixed-image landmark inside the grid:

* **error** = distance in mm between the moving landmark and the fixed landmark
  mapped through the ensemble-mean displacement and the pre-alignment;
* **initial error** = the same distance with zero displacement (context only).

Signals sampled at the fixed landmark (linear interpolation):

| Signal | Definition | Role |
| --- | --- | --- |
| `spread` | ensemble spread (mm) | target |
| `ice` | forward-then-reverse cycle distance with the two ensemble means (mm); undefined where the forward image leaves the grid | principal comparator |
| `residual` | absolute fixed minus warped-moving intensity on the grid; undefined where the mapped point leaves the grid | comparator |
| `jacobian` | absolute Jacobian determinant of the mean field minus 1 | comparator |
| `displacement` | magnitude of the ensemble-mean displacement (mm) | **new** comparator: a trivial "large motion means large error" baseline that needs no ensemble |

Landmarks whose fixed point is outside the grid are excluded and counted.
Landmarks where one comparator is undefined are excluded for that comparator only
and counted.

## Analysis

The inferential unit is the case. Each cohort is analysed separately.

**Primary, per cohort.** Within-case Spearman correlation of spread with error.
Reported: median over cases; number of positive cases; exact one-sided sign test
against 0.5; 95% percentile bootstrap interval for the median (10,000 resamples of
cases, seed 20261213). A case that is not target-complete counts as not assessable
and is listed; it is not replaced.

**Comparators.** For each comparator, the same per-case Spearman; the paired
per-case difference (spread minus comparator); its median and bootstrap interval.
Verdict: *spread better* if the interval is above zero, *comparator better* if
below, otherwise *no established difference*.

**Ranking curves.** Per case, normalized AURC (0 = oracle, 1 = random ranking),
defined as in `scripts/ranking_metrics.py`; median per cohort per signal.

**Blind spots.** Existing rule: error at or above the case 75th percentile and
signal at or below the case 25th percentile. Counts and affected cases.

**Accuracy context.** Per case mean initial error, mean, median and 90th
percentile error after registration. These describe the frozen estimator's
registration quality; they are not a target.

**Sensitivity (Lung-DIR-QA).** The full primary and comparator analysis repeated
with the all-zero-based index reading.

**Secondary: calibrated radii (Lung-DIR-QA only).** The frozen M6 hierarchical
conformal construction (`truemargin.hierarchical_conformal`), each case one group,
score `error / signal`. Odd-numbered cases calibrate, even-numbered cases evaluate
(15 and 15, fixed by case number). Nominal coverage 90% and 95%. Reported for
`spread`, `ice` and `displacement`: threshold, mean and minimum per-case coverage
on the evaluation cases, median and maximum per-case median radius. POPI is too
small for a split and is not calibrated.

## What will be claimed, and what will not

A cohort result is called *informative* only if its median spread correlation is
positive and its bootstrap interval excludes zero. A comparator advantage is
claimed only from the paired interval. Results apply to this estimator at a 2 mm
grid on these two datasets. They do not establish clinical usefulness, behaviour
of other registration methods, or performance on DIR-Lab or Learn2Reg. Lung-DIR-QA
landmark error includes its own annotation error.

## Execution

`.github/workflows/open-lung-landmark-study.yml`, started by hand
(`workflow_dispatch`), one job per case (36 jobs), then one aggregation job that
runs `scripts/open_lung_analyze.py`. Per-case records (per-landmark values, no
coordinates, no images) and the summary are uploaded as artifacts and then
committed under `results/open_lung/` with the run identifier. A failed or timed-out
case job is rerun once with unchanged settings; both attempts are recorded.
