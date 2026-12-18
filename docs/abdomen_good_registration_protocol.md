# Abdomen and liver: does disagreement still rank error when the alignment is good?

Written on 2026-12-18, before any registration below has run. Nothing in this
plan has been looked at under the new settings.

## Why

The abdomen and liver test (`docs/abdomen_liver_elastix_result.md`) used the
lung settings unchanged. The registrations were poor: median per-case mean
landmark error 11.9 mm on abdomen and 6.3 mm on liver (uniGradICON in the
size-matched test was no better: 11.6 and 5.2 mm, means 18.2 and 13.2 mm).
Disagreement ranked error on both organs (median rho 0.67 and 0.46), but an
outside reviewer's point stands: ranking big failures is easier than ranking
small errors. This test asks whether the ranking holds when the registrations
are good.

## Data, and why there is no fresh set

* Abdominal-DIR-QA (Zenodo 14362785, 30 pairs) and Liver-DIR-QA (Zenodo
  13738577, 40 pairs), as before. Both are spent: their landmarks were read in
  the earlier test and in the size-matched test.
* Searched on 2026-12-18 for unopened abdomen or liver CT pairs with landmark
  pairs: Zenodo (all versions of both records; the 2024 liver version is a
  30-case subset of the 40), the authors' other releases (Lung-DIR-QA only),
  LiMT 2025 and 3DLAND 2026 (segmentation and lesion labels, no registration
  landmarks), Learn2Reg AbdomenCTCT (between patients, labels only). None
  found. The `flagged_landmarks` files in the abdominal archive were never read,
  but the authors flagged them as unreliable, so they cannot serve as a test.
* So the test reuses landmarks that have been seen, with registrations that have
  not. Evidence level: re-used test data, new registrations, setting chosen on
  other patients. Every public sentence about this result says so.

**Patients shared between the two sets.** The abdominal paper says 25 of its
scans also appear in the liver set. Before anything else runs, a script that
reads images only (no landmark file) matches each liver pair to an abdominal
pair of the same patient: the liver fixed image is resampled into the abdominal
fixed image's physical frame and matched if normalized correlation inside the
overlap is at least 0.9. Matched pairs form one patient group. The match table
is committed before step 1.

**Split.** Patient groups are sorted by their smallest case id and shuffled with
`numpy.random.default_rng(20261219)`; groups alternate between the tuning half
and the test half in that order. Every case of a patient lands in one half.

## Step 1: tune on the tuning half, by landmark error only

**Candidates, fixed now (8 settings),** as in the breath-hold study: B-spline
stage Par0049 or Par0011 (ElastixModelZoo, pinned commit and hashes as in
`elastix_backbone.py`), affine stage first off or on, fixed-image organ mask off
or on.

**Organ masks.** TotalSegmentator 2.18.0 (`--task total --fast`, Apache-2.0),
run on every image before step 1, images only.

* Liver set: the liver label, dilated by 10 mm (the dataset authors cropped to
  the liver plus about 10 mm).
* Abdominal set: liver, spleen, both kidneys, pancreas, gallbladder, aorta,
  inferior vena cava, portal and splenic vein, dilated by 10 mm. Stomach, bowel
  and colon stay out: their contents change between scans taken weeks apart,
  which is why the dataset authors overwrote them before registering.
* A mask with fewer than 1,000 voxels on the 2 mm grid counts as failed; that
  setting then fails for that case.

**Run.** One registration per case (member 0: no offset, seed `RANDOM_SEED_BASE`),
forward direction, on the 2 mm analysis grid. Score: per-case mean landmark error,
primary reading.

**Selection.** Per organ, the setting with the lowest median per-case mean
error on the tuning half. Ties within 0.1 mm go to the cheaper setting (fewer
stages, then no mask). A setting that fails on more than 10% of tuning cases is
out. No uncertainty signal is computed in step 1.

**Bar for "good".** The chosen setting must reach a median per-case mean error
of at most 3.0 mm on the tuning half (the breath-hold lung setting reached
2.9 mm; AAPM TG-132 asks for errors within about 2 mm). Two outcomes are fixed
now:

* Bar met: step 2 runs and the claim is about good registrations.
* Bar not met, but at least 30% lower than the lung setting on the same tuning
  cases: step 2 runs and the claim is about "better, not yet good"
  registrations.
* Less than 30% gain: step 2 does not run; the result is reported as "no
  setting among the eight registers these abdomens well".

The chosen setting per organ is then frozen in code, pushed, and merged before
step 2 runs.

## Step 2: test on the test half

**Run.** The nine-member offset ensemble (`OFFSETS_MM`, unchanged), forward and
reverse, at the chosen setting, scored with the unchanged scoring code. Liver
results use the primary reading; the two sensitivity readings are reported next
to it.

**Hypotheses.** Case bootstrap, 10,000 resamples, seed 20261219, 95% intervals.

* **H1 (primary, per organ, Holm over the two organs):** disagreement ranks
  landmark error within case: median Spearman rho above 0 (interval above 0)
  and sign test p < 0.05.
* **H2 (key secondary): the ranking holds up.** Per case, rho at the new
  setting minus rho at the lung setting (the existing records, same test
  cases). "Ranks about as well on good registrations" is allowed only if the
  interval of the median difference lies above -0.15.
* **H3 (secondary):** the combined score (weight 0.4, unchanged) against
  disagreement and against the round-trip check, as in the breath-hold test.
* **Secondary, reported whatever they show:** rho within cases whose mean error
  is at most 3 mm; the review budget (top 10% of landmarks per pair, errors
  above 3 mm) for disagreement, round trip and combined; coverage of the
  lung-fitted 90% radius; mean error before and after.

## What would limit it

* The landmark pairs carry about 1 mm of placement error (0.7 +/- 1.2 mm on
  phantoms for the abdominal set). When registrations reach that level, no
  signal can rank error well, so a fall in rho at small errors may be label
  noise. The share of landmarks with error under 1.5 mm is reported.
* The landmarks were placed with registration help (pTVreg, GroupRegNet). A
  setting close to those methods may look better than it is.
* Masks come from a segmentation model, not from the dataset.
* About 35 test cases (roughly 15 abdomen, 20 liver) and re-used landmarks: an
  evidence level below a fresh test.

## Compute

Masks: 140 images. Step 1: 8 settings x about 35 cases = 280 single
registrations. Step 2: about 35 cases x 2 directions x 9 members. GitHub
Actions (public data, as in the earlier abdomen and liver run) or the Mac.
