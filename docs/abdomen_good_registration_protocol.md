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
scans also appear in the liver set, and its README lists the 25 case pairs
(`ABD_TO_LIVER` in `src/truemargin/abdomen_good.py`, copied on 2026-12-18). Two
cases are also linked when their fixed images have the same size, voxel size and
source origin in the archive headers, which the earlier records already hold.
That rule reads headers only, no landmark file. It adds three links the table
lacks (liver 22 with liver 14, liver 23 with abdomen 8, liver 24 with liver 15).
Linked cases form one patient group; the groups and the split are written to
`results/abdomen_good/split.json` and committed before step 1.

**Split.** Patient groups are sorted by their smallest case id and shuffled with
`numpy.random.default_rng(20261219)`; groups alternate between the tuning half
and the test half in that order. Every case of a patient lands in one half.

## Step 1: tune on the tuning half, by landmark error only

**Candidates, fixed now (8 settings),** as in the breath-hold study: B-spline
stage Par0049 or Par0011 (ElastixModelZoo, pinned commit and hashes as in
`elastix_backbone.py`), affine stage first off or on, fixed-image organ mask off
or on.

**Organ masks.** TotalSegmentator 2.18.0 (task `total`, fast model, on CPU, Apache-2.0),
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
  cases; cases the earlier run lost are left out of H2 only). "Ranks about as well on good registrations" is allowed only if the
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
* 36 test cases (15 abdomen, 21 liver) and re-used landmarks: an
  evidence level below a fresh test.

## Compute

Masks: 140 images. Step 1: 8 settings x 34 tuning cases = 272 single
registrations. Step 2: 36 cases x 2 directions x 9 members. On Kush's Mac:
itk-elastix 0.25.4 crashes on Linux with the Par0011 files (seen in the cloud
container and on Actions during the breath-hold tuning), while the Mac ran all
536 breath-hold tuning registrations. Running Par0049 on Linux and Par0011 on
the Mac would mix machines inside one comparison, so all of it runs on the Mac.

## Running steps 0 and 1 (Mac)

`results/abdomen_good/split.json` holds the groups and halves
(`scripts/abdomen_good_split.py`, headers only). Then, with the `realdata` and
`elastix` extras plus `TotalSegmentator==2.18.0`:

    python scripts/abdomen_good_study.py masks --cohort abd --case case1 --workdir W --out masks
    python scripts/abdomen_good_study.py tune --setting par0011+affine+mask --cohort abd \
        --case case1 --masks masks --workdir W --out tune
    python scripts/abdomen_good_study.py select --tune tune \
        --split results/abdomen_good/split.json --out results/abdomen_good/step1.json

`masks` runs for all 70 cases (step 2 may need them); `tune` refuses test-half
cases. The step 2 runner is written, tested and merged after `step1.json` fixes
the settings.

## Amendment 1 (2026-12-21): machine and thread change

Written before any step 1 run that counts. The Mac named above has been offline
since 2026-12-19, and none of its partial outputs are used here. Steps 0 and 1
restart from scratch on one Linux workstation (WSL2 Ubuntu 24.04, Ryzen 7
9800X3D), so no comparison mixes machines. Masks still run on CPU, as frozen.

A crash check on two tuning cases (abdomen 1, liver 1) with the runner unchanged
gave: Par0049 without affine or mask completed on both; all four Par0011 settings
crashed on both with a segmentation fault inside elastix (8 of 8). On abdomen 1,
Par0011's affine stage alone completed and its first B-spline stage alone
crashed. The two B-spline stages completed when elastix ran in one thread, and
also with four threads and `UseMultiThreadingForMetrics` set to "false".

Change: every registration, for all eight settings, runs with
`UseMultiThreadingForMetrics` "false". This changes how the metric sum is
computed, not the metric, sampler, grid, iterations or seed. Repeating the two
B-spline stages on abdomen 1 gave an identical field for each workaround. The two
workarounds differ from each other (body voxels: median 0.09 mm, 99th percentile
1.2 mm, maximum 21 mm), so small rounding differences can grow in places and one
fixed way of running is used throughout. No landmark was used in this check. Settings, split,
seed, masks, scoring, selection rule and bars are unchanged. Step 2, if it runs,
uses the same switch.

Masks are made only for tuning-half cases in this step. Test-half landmarks are
not read; their masks wait until step 1 has fixed the settings.

The two crash-check registrations that completed (Par0049) wrote tuning-half
landmark errors under the unamended threading. They are discarded and re-run.

Runner: `python scripts/abdomen_good_local.py all --root ROOT`, then `select` as
above.

Memory: on 2026-12-21 one job (abdomen 21, Par0011) was killed by the system for
lack of memory, not by elastix. Jobs killed that way, or held back because the
machine has too little memory, are not setting failures. They are run again with
more memory, and `select` runs only after all 272 jobs have been run to their
own end. This rule was written before any tuning error was looked at.

## Amendment 2 (2026-12-22): step 2 for liver only

Written after step 1 (`docs/abdomen_good_step1_result.md`) and before step 2. No
test-half landmark has been read under the new settings, and no test-half case
has been registered with them. The earlier test's results on these cases, at the
lung setting, are public and were known.

**What goes on.** Step 1 gave "good" for liver (Par0011, affine, mask) and "stop"
for abdomen. Step 2 runs on the 21 test-half liver cases. The setting is
`STEP2_SETTING` in `src/truemargin/abdomen_good.py`; the runner is
`scripts/abdomen_good_step2.py`, which refuses to start before it is merged.

**H1 with one organ.** The plan corrected for two organs with Holm. Only one is
left, but the threshold is not relaxed: liver has to pass the first Holm step for
two organs. All of these must hold:

* two-sided sign test p < 0.025, over all 21 cases, with a majority positive
  (17 of 21 or more);
* the 97.5% bootstrap interval of the median rho lies above 0 (the 95% interval
  is reported too);
* at most two of the 21 cases could not be assessed. A case that could not be
  assessed counts as not positive.

The plan did not say one-sided or two-sided; two-sided is the stricter reading.
Nothing is claimed for abdomen, and the claim is never worded as covering both.

**Unchanged.** H2 (margin -0.15), H3, the secondary list, the bootstrap seed and
resamples, the nine-member ensemble and the scoring code. H3 stays secondary: two
earlier tests did not show the combined score to beat disagreement alone.

**Fixed now, reported next to H1 and not part of the pass rule.** Some test
patients appear in more than one liver case, so H1's median and interval are also
given with one value per patient (the mean over that patient's cases).

**Running.** The mask of the image that is held fixed is used: the fixed scan's
mask forward, the moving scan's in reverse. A mask that is too small makes that
direction incomplete. `UseMultiThreadingForMetrics` is "false", as in Amendment 1.
Jobs stopped for lack of memory are run again. `analyze` runs only when every job
has reached its own end.

    python scripts/abdomen_good_step2.py run --root ROOT
    python scripts/abdomen_good_step2.py analyze --root ROOT --out results/abdomen_good/step2.json
