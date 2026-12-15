# DIR-Lab 4DCT landmark protocol: elastix backbone

**Status: frozen before any DIR-Lab coordinate file was opened.** This file is
merged before the run code, and the run code is merged before the run. The git
history records the order. Any later change to a frozen choice is a deviation and
is reported as one, next to the result it affects.

## Why this study

Every TrueMargin landmark result so far uses landmarks that were placed with
registration help (Lung-DIR-QA, Abdominal-DIR-QA, Liver-DIR-QA). Agreement with
those landmarks is partly agreement with the pipeline that helped place them.
DIR-Lab 4DCT (Castillo et al. 2009, 2010) gives 300 landmark pairs per case at the
extreme phases, placed by experts without a registration in the loop. It is the
standard lung benchmark, so it also lets the backbone's accuracy be read against
published numbers. Two questions:

> 1. On DIR-Lab 4DCT, does the ensemble spread still rank the elastix backbone's
>    own landmark error?
> 2. Does the error radius fitted only on Lung-DIR-QA still cover about 90% of
>    DIR-Lab landmark errors?

## Data and access

* The ten official packets (`Case1Pack.zip` to `Case10Pack.zip`) were acquired
  on 2026-10-07 from the password-gated DIR-Lab pages. Their sizes and SHA-256
  hashes are in `research/DIRLAB_PREOUTCOME_QUALIFICATION_2026_10.md`. The run
  refuses any packet whose hash differs.
* DIR-Lab data may be used but not redistributed. Images, landmark files and
  anything that contains a landmark coordinate stay outside Git, outside GitHub
  Actions (artifacts of a public repository are downloadable) and outside any
  public storage. The run happens on a private machine.
* Only summaries leave that machine: per-case and pooled statistics, and
  per-landmark error and signal values without coordinates. The exact use terms
  shown on the access page are recorded in `RUN.json` before the run. If those
  terms rule out publishing per-landmark values, only per-case values are
  published and that is reported.

## Cases, phases and landmarks

* All ten cases are registered and scored. The primary analysis uses the nine
  cases other than case 7 (see "Amendment 1"); all ten are reported as a
  sensitivity check. T50 (maximum exhale) is fixed and T00 (maximum inhale) is
  moving, as frozen in the October qualification record. Only the 300-landmark
  extreme-phase files are used; the 75-landmark intermediate files are not read.
* Images: int16, little-endian, x fastest, raw slice order kept
  (`truemargin.dirlab_reader`). Geometry and spacing are the recorded public
  values (`truemargin.dirlab.DIRLAB_4DCT_CASES`).
* Landmark rows are (RL, AP, SI), one-based at the voxel centroid. They become
  zero-based indices by subtracting one from each column, with no axis swap and
  no sign change (`one_based_rl_ap_si_to_zero_based_index_xyz`), then
  millimetres by multiplying by the spacing in an origin-zero, identity-direction
  frame (`index_xyz_to_native_physical_mm`). This is the only reading. It was
  fixed from the documentation and the image audit
  (`research/DIRLAB_DECODER_AUDIT_2026_10.md`) without looking at a coordinate.
* A case is complete when both directions of all nine members finish. A case
  that fails or times out is recorded as `target_incomplete` and counted, not
  rerun with other settings. The same machine reruns a case only after a
  hardware or runner failure, and that is reported.

## Frozen backbone, ensemble, grid and signals

Unchanged from the lung elastix study
([protocol](open_lung_elastix_protocol.md)) and the abdomen and liver study
([protocol](abdomen_liver_elastix_protocol.md)): elastix `Par0049` lung
settings, the nine members with fixed initial offsets and seeds, the
landmark-free geometric centre pre-alignment, the 2 mm isotropic analysis grid,
forward and reverse runs, `open_lung_run_case.score_case`, and the five signals
(spread, ICE, residual, Jacobian deviation, displacement). Nothing is tuned for
DIR-Lab. The October runtime timeout was the older SimpleITK baseline on a
3-hour notebook limit, not elastix; the largest DIR-Lab grid
(about 250 × 250 × 170 points) is close to the slowest Lung-DIR-QA case.

## Analysis

All scripts are the merged versions, unchanged.

1. **Ranking (question 1, primary).** `scripts/open_lung_analyze.py`: per-case
   Spearman rho of spread against error, the median with the frozen case
   bootstrap interval (10,000 resamples), sign test, AURC, blind spots,
   comparator verdicts against ICE, residual, Jacobian and displacement.
2. **Radius transfer (question 2).** `scripts/abdomen_liver_transfer.py` with
   `--lung results/open_lung_elastix`: the M6 radius fitted only on Lung-DIR-QA,
   at 90% (primary) and 95%, for spread, ICE, displacement and a constant radius,
   with the in-domain odd/even reference.
3. **Secondary, frozen elsewhere, run unchanged:**
   * error predictor v2 transfer (`scripts/error_predictor_v2.py transfer`,
     PR 157);
   * Baarda closure test (`scripts/closure_test.py test`, PR 157);
   * learned versus constant sharpness
     (`scripts/learned_vs_constant.py test`, PR 161);
   * Learn2Reg-style TRE summary (per-case mean, then mean, population SD and
     0.7 quantile) as accuracy context.

## What will be claimed, and what will not

* "The spread ranks error on expert landmarks" only if the median rho interval
  is above zero and the sign test p is below 0.05. With ten cases the interval
  will be wide; a null result is reported as a null result.
* "The lung-fitted radius transfers" at 90% only if the interval for mean case
  coverage contains 0.90 or lies above it. Below it, the result is
  "under-covers", with the gap.
* Secondary analyses use the pass rules in their own protocols.
* DIR-Lab TRE is compared with published elastix numbers as context only: the
  2 mm grid and untuned lung settings are not a bid for the leaderboard.
* Ten cases from one centre. No claim reaches beyond that.

## Unsealing

The coordinate members are opened only by the run, after this protocol and the
run code are merged. The run records in `RUN.json` the commit, the packet hashes,
the hash of each landmark member and the time it was first read.

## Amendment 1 (2026-12-15, before any coordinate file was opened)

**Case 7 is excluded from the primary analysis.** In October 2026 an earlier
version of this project ran registration pilots on DIR-Lab case 7 with the older
SimpleITK hyperparameter ensemble, under a different protocol
([external lung protocol](external_lung_validation_protocol.md)). The records in
this repository (`research/CASE7_*`, `research/STATE.md`, PRs 77 to 111) say
those runs used images only and that the landmark coordinates stayed sealed.
Some local files from those runs (dated 11 and 12 October, with names that
mention a run and a decision) are outside this repository, and their contents
have not been checked. An outcome from case 7 could therefore have been seen.
To keep the primary test clean, it uses cases 1 to 6 and 8 to 10. Results with
all ten cases are reported next to it as a sensitivity check. If the two
disagree, the nine-case result is the one that counts.

No record suggests that any other case had a registration run or that any
coordinate file was opened. Image-only reading of the other cases (the decoder
audit in October) used no landmark and no registration output.

The October protocol (Learn2Reg, with DIR-Lab as a fallback, on the older
ensemble) was never run to a landmark result and is not continued. This study
replaces it for DIR-Lab; nothing in it changes the October records.

With nine cases, the case bootstrap interval for the median rho will be wide.
That is a known limit, not a reason to change the rule.
