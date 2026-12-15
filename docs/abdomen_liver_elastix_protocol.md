# Abdomen and liver CT landmark protocol: elastix backbone

**Status: frozen before any landmark error was computed on these datasets.** This
file, `src/truemargin/open_abdomen.py`, the abdomen and liver loader in
`scripts/open_lung_run_case.py`, `scripts/abdomen_liver_transfer.py`, their tests
(`tests/test_abdomen_liver_study.py`) and the workflow
`.github/workflows/abdomen-liver-elastix-study.yml` are merged before the workflow
is run. The git history records the order. Any later change to a frozen choice is a
deviation and is reported as one, next to the result it affects.

## Why this study

Every TrueMargin result on real scans so far is on lung CT. Lung registration has
high contrast between air and tissue, and the elastix settings used here were
published for lung. Abdominal organs are lower in contrast, slide against each
other, and change shape with bowel content. Two questions follow:

> 1. On abdominal and liver CT, does the ensemble spread still rank the elastix
>    backbone's own landmark error?
> 2. Does an error radius fitted only on lung CT still cover about 90% of
>    abdominal and liver landmark errors, or does it need to be fitted again?

The lung studies are not changed. This study writes to
`results/abdomen_liver_elastix/`.

## Data

Both datasets are open (CC BY 4.0) and come from the same group:

| Cohort id | Dataset | Zenodo record | Archive | Expected pairs |
| --- | --- | --- | --- | ---: |
| `abd` | Abdominal-DIR-QA (Criscuolo et al.) | 14362785 | `nifti_format.zip` | 30 |
| `liv` | Liver-DIR-QA (Criscuolo et al.) | 13738577 | `Dataset.zip` | 40 |

**Case rule.** A case is every case number whose two images
(`caseN_img1`, `caseN_img2`) and two landmark files (`caseN_landmarks1.txt`,
`caseN_landmarks2.txt`) are all in the archive. The list is built from the archive
listing when the workflow starts (`open_abdomen.cases_from_listing`) and saved as
`results/abdomen_liver_elastix/cohorts.json`. A count different from the expected
number is reported, not fixed.

Image 1 is fixed and image 2 is moving, as in Lung-DIR-QA. Only the normal
landmark files are used. Abdominal-DIR-QA also ships `caseN_flagged_landmarks*.txt`
files; they are not read.

About 25 abdomen cases share images with liver cases (the Abdominal-DIR-QA README
lists them). The two cohorts are reported separately and never pooled, so no
patient counts twice in one number.

## What was looked at before freezing

The format preflight (`scripts/abdomen_liver_preflight.py`, PRs 139, 141 and 142,
runs 49427775048 and 49431367291) read headers, landmark rows and image
intensity at the landmarks. It computed no registration and no landmark error.

* **Abdomen.** Images are `.nii.gz` with direction diag(-1, -1, 1) and origin 0.
  Under a zero-based reading of the landmark rows the mean intensity at the
  landmarks was the highest of the three readings on every file checked (for
  example case 1, 1144 against 1119 one-based). Vessel bifurcations are bright on
  contrast CT, so the zero-based reading is the primary and only reading.
* **Liver.** Images are `.nii` with identity direction. The intensity test could
  not separate the readings (differences of 1 to 8 units). Matching liver
  landmarks against abdomen landmarks on shared images did not settle it either,
  because the shared images are not voxel-identical (best correlation 0.90 for
  abdomen case 1 and liver case 4). **The liver landmark convention is therefore
  not confirmed.** The zero-based reading is primary, and two sensitivity readings
  are reported with it: all three columns one-based, and only the slice column
  one-based.
* The MATLAB copy of Abdominal-DIR-QA could not be matched to the NIfTI arrays, so
  it is not used.

## Geometry

`open_lung.analysis_geometry` requires the fixed image to have identity
direction. Both images of every case are put in an identity-direction frame with
origin 0 before anything else (`open_abdomen.identity_frame`). Landmark rows are
voxel indices, so they are mapped to millimetres in that same frame. This is the
same reflection for both images: voxel spacing and every landmark distance in
millimetres are unchanged. The source direction and origin are kept in each
record (`source_frames`). Pre-alignment is the same landmark-free geometric centre
translation used for Lung-DIR-QA.

## Frozen backbone, ensemble, grid and signals

Unchanged from the lung elastix study
([protocol](open_lung_elastix_protocol.md)): elastix `Par0049` lung settings, nine
members with fixed initial offsets and seeds, 2 mm isotropic analysis grid, forward
and reverse runs in separate jobs, the same scoring code
(`open_lung_run_case.score_case`) and the same five signals (spread, ICE, residual,
Jacobian deviation, displacement). The lung settings are used on purpose: the
question is how the same pipeline behaves on a new body region, not how well it can
be tuned for one.

## Analysis

1. **Ranking (question 1).** `scripts/open_lung_analyze.py` on the new records,
   per cohort and reading: per-case Spearman rho of spread against error, the
   median with a case bootstrap interval, sign test, AURC, blind spots,
   comparator verdicts and accuracy context. The abdomen primary reading is the
   primary result. Liver results are secondary because of the unconfirmed
   convention; a liver conclusion is drawn only if it holds under all three
   readings.
2. **Error radius transfer (question 2).** `scripts/abdomen_liver_transfer.py`.
   The radius is the frozen M6 construction: radius = signal × threshold, where
   the threshold is the equal-case conformal quantile of error / signal.
   * Fit only on the elastix Lung-DIR-QA records (`results/open_lung_elastix`,
     primary reading, every complete case).
   * Test on every complete abdomen case and every complete liver case (each
     reading).
   * Signals: spread, ICE, displacement, and a constant signal (one fixed radius
     in mm for every landmark), which is the baseline.
   * Report at 90% (primary) and 95%: mean and minimum case coverage, a case
     bootstrap 95% interval for the mean (2,000 resamples, seed 20261215), and
     the median case radius.
   * In-domain reference: the same construction fitted on odd case numbers of the
     test cohort and evaluated on even ones.

## What will be claimed, and what will not

* "The spread ranks error on abdominal CT" only if the abdomen median rho has a
  bootstrap interval above zero and the sign test p is below 0.05.
* "The lung-fitted radius transfers" at 90% only if the abdomen interval for mean
  case coverage contains 0.90 or lies above it. If the interval lies below 0.90,
  the result is "under-covers on abdomen", with the size of the gap. A radius that
  covers but is much wider than the in-domain reference is reported as
  conservative, with both widths.
* "Spread-scaled radius is better than a constant radius" only if, on the same
  cohort, its coverage interval overlaps or exceeds the constant one and its median
  radius is smaller. Otherwise no such claim is made.
* Abdomen and liver landmarks were placed with registration help (as in
  Lung-DIR-QA). Agreement with them is agreement with that pipeline.
* The 2 mm grid limits accuracy. No comparison with published abdominal
  registration accuracy is made.

## Execution

Runtime: the slowest lung case (250 × 250 × 188 grid points or fewer) took about
3 hours per direction. The largest abdomen images seen in the preflight
(512 × 512 × 460 at about 1 mm) give a grid of about 250 × 250 × 230, so some cases
may reach the 355-minute job limit. A case that does not finish is recorded as
`target_incomplete` and counted in the summary, not rerun with other settings.

Started by hand with `workflow_dispatch` on
`.github/workflows/abdomen-liver-elastix-study.yml` with `cases=all`. The last job
pushes the records, `summary.json`, `transfer.json`, `cohorts.json` and `RUN.json`
to a branch `abdomen-liver-elastix-results-<run>-<attempt>`, which arrives through
a pull request.
