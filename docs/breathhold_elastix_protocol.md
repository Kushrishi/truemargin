# Breath-hold lung settings and a fresh combined-score test

Written on 2026-12-16, after the DIR-Lab COPDgene result
(`docs/combined_ranker_result.md`) and before any landmark of the fresh test set
below was downloaded. COPDgene is now spent as a test set and becomes
development data.

## Why

On COPDgene, the unchanged Par0049 settings left a mean landmark error of
11.5 mm (23.4 mm before registration). Breath-hold inhale and exhale scans move
far more than 4DCT phases, and our pipeline runs Par0049 alone, with no affine
step and no lung mask. In the two worst cases the round-trip check ranked error
backwards (ρ −0.15 and −0.17), which is why the combined score did not beat
disagreement alone there. On Lung-DIR-QA, where registration was good (3.3 mm),
the combined score beat disagreement alone by +0.059 (0.038 to 0.104), 25 of 29
cases, in sample.

## Part 1: tune the registration on development data only

**Development data.** Lung250M-4B (Falta et al., NeurIPS 2023) training pairs
from its CC-BY subsets: L2R-LungCT (cases 057 to 083), TCIA-Ventilation (084 to
103 without 094 and 097) and TCIA-NLST (012 to 033). Accuracy is scored against
the dataset's automatic CorrField correspondences, not manual landmarks. The
COPDgene cases (spent) are a second check, on Kush's Mac only, under the DIR-Lab
terms.

**Candidates, fixed now (8 settings).** Each combination of:

* B-spline stage: Par0049 (current) or Par0011 (Staring, EMPIRE10, normalized
  correlation), both from the ElastixModelZoo at the pinned commit, hashes
  recorded when first downloaded;
* an affine stage before the B-spline: off or on (Par0011's affine file);
* the dataset's lung masks for the fixed image: off or on.

**Selection rule.** The setting with the lowest median per-pair mean error
against CorrField points on the development pairs. Ties within 0.1 mm go to the
cheaper setting (fewer stages, then no mask). Selection uses registration error
only; no uncertainty signal is looked at, so the ranking test below stays clean.
The chosen setting, the nine-member offset ensemble (`OFFSETS_MM`, unchanged) and
the combined-score weight (0.4, unchanged) are then frozen in a merged PR before
the fresh landmarks are downloaded.

## Part 2: fresh test

**Data.** The Lung250M-4B validation pairs that carry manual landmarks and a
CC-BY licence: L2R-LungCT 054, 055, 056; TCIA-Ventilation 094, 097; TCIA-NLST 114
to 123. That is 15 pairs with 100 landmarks each. EMPIRE10 pairs 002 and 008 are
left out (not CC-BY) and 113 is left out (COPDgene, spent). The landmark file
(`evaluation/lms_validation.pth` in the dataset's repository) is not downloaded
until the run code is merged; its SHA-256 is recorded at first download.

**Loader check.** Initial landmark distances per pair are compared with the
values the dataset paper reports; any mismatch above 0.1 mm stops the run.

**Hypotheses.** Case bootstrap of the median within-case difference in Spearman
ρ, 10,000 resamples, seed `BOOTSTRAP_SEED`.

* **H1 (primary):** the combined score ranks landmark error better than
  disagreement alone (95% interval above 0).
* **H2:** the combined score ranks error better than the round-trip check alone
  (a second replication of the COPDgene result).
* **Context:** mean error before and after registration; ρ for each signal;
  blind spots.

H1 is the only new claim. If it fails, the combined score is reported as better
than the round-trip check only.

**Power.** Resampling 15 cases from the Lung-DIR-QA differences gives about 0.9;
those differences are in sample, so this is optimistic. If the gain is near zero,
as on COPDgene, the test will say so.

## Limits known in advance

Five of the 15 test pairs are inhale and exhale scans; the NLST pairs are
follow-up scans a year apart, a different kind of motion. Results are reported
for the two groups as well as pooled, and only the pooled result is the test.
Tuning against automatic correspondences can favour settings that match how
those correspondences were made.

## Part 1 result and frozen setting

Added on 2026-12-17, after Part 1 and before any landmark of the test set was
downloaded. Part 1 ran on Kush's Mac; the operational choices below were written
down before the eight settings were ranked.

**How Part 1 was run.** Scan `_1` fixed and `_2` moving, the dataset's own
direction. The same 2 mm analysis grid, centre pre-alignment and fill rule as the
Lung-DIR-QA study. Par0011 means its affine file and its two B-spline files
(`bspline1_s`, then `bspline2_s`) in published order. "Mask on" passes the
dataset's lung mask of the fixed scan, nearest-neighbour on the grid, to every
stage. In the affine stage `AutomaticTransformInitialization` is set to `"false"`:
the images are already pre-aligned, and recentring would cancel the ensemble's
starting offsets. Error of a pair is the mean distance over CorrField points
inside the grid. Elastix ran with 4 threads and `RandomSeed` 1000.

**Result on the 67 development pairs** (all 536 registrations valid; median of
the per-pair mean error against CorrField points; 15.5 mm before registration):

| Setting | Median (mm) |
| --- | ---: |
| Par0049 (current) | 6.43 |
| Par0049, mask | 4.93 |
| Par0049, affine | 5.68 |
| Par0049, affine, mask | 4.06 |
| Par0011 | 5.34 |
| Par0011, mask | 3.06 |
| Par0011, affine | 4.85 |
| **Par0011, affine, mask** | **2.90** |

No other setting is within 0.1 mm, so the rule picks **Par0011 with the affine
stage and the fixed-image lung mask**. Second check on the 10 spent COPDgene
cases (one registration per case; masks made by thresholding, because the
archives hold none; the case 2 mask covers only 48% of its landmarks): mean
landmark error 3.43 mm against 11.39 mm for Par0049 (23.4 mm before), lower in 10
of 10 cases. That check did not enter the choice.

**Deviations from the plan above.**

1. Each candidate was scored with one registration per pair (zero offset), not
   the nine-member ensemble: 67 pairs × 8 settings × 9 members did not fit on
   one machine in a night. The ensemble is used unchanged in Part 2.
2. The dataset's `corrfieldTr/case_103.csv` has one malformed value (line 71,
   `75.6-`; identical on a fresh download). Rows that do not parse as six numbers
   were dropped: 1 of 4,614 rows in case 103, none elsewhere.

**Frozen for Part 2.** `elastix_backbone.BREATHHOLD_FILES`, ElastixModelZoo
commit `da9f08f35ca3ff8cd6603559f8cc793ee6f91728`:

* `models/Par0011/Parameters.Par0011.affine.txt`, SHA-256
  `d02b9127eb96c22d00b99782607206e2548187fb202807f6fff5582822d45d6a`
* `models/Par0011/Parameters.Par0011.bspline1_s.txt`, SHA-256
  `6c0aae020db841e696f1e8944ce891e0efc7992624e0e8530c59fcf55a4d83a6`
* `models/Par0011/Parameters.Par0011.bspline2_s.txt`, SHA-256
  `0fb821968ca514ad1125eb1aef7493a7d45b356cb2eb3483814962ef956e337d`

Forward registration uses the lung mask of scan `_1`, reverse the mask of `_2`,
each from the dataset's `masksTs`. The nine offsets (`OFFSETS_MM`), seeds,
threads, grid, scoring code and combined weight 0.4 are unchanged. The runner is
`scripts/lung250_study.py`; its `landmarks` step refuses to run unless the
checkout is clean and its commit is on `main`.

**Loader check, made concrete.** The dataset paper reports initial distances for
the validation set only pooled over its 17 pairs (supplement Table 3, "initial":
mean 14.02, quartiles 8.18, 12.21 and 18.07 mm), not per pair. The check
therefore computes the same four numbers over every pair in the landmark file and
stops the study if any differs by more than 0.1 mm, if the file does not hold
exactly 17 pairs, or if a test pair is missing. The landmark file is read without
PyTorch by a reader that accepts only plain tensors.

## Amendment: loader check scope

Added on 2026-12-18, after the loader check stopped the run and before any
registration of a test pair. The landmark file (SHA-256
`668d6cb7c804c6b1ca6e00f4de58a4a798792ff87a33e7827ca430c0717c2c55`) holds 27 pairs:
the 17 validation pairs and the 10 DIR-Lab COPDgene test pairs (104 to 113, 300
landmarks each). The frozen check pooled all 27 (mean 15.45 mm) and stopped the
study, as written. The paper's validation row covers the 17 validation pairs only,
so the check now pools those and leaves out 104 to 113. Over the 17 pairs it gives
14.0165, 8.1803, 12.2128 and 18.0678 mm against 14.02, 8.18, 12.21 and 18.07 (largest
difference 0.0035 mm). These numbers were computed after the stop, to find its
cause. They are initial distances only; no registration error and no uncertainty
signal of a test pair has been computed. The test pairs carry 79 (case 054), 99
(cases 055, 056) or 100 landmarks, not 100 each as written above. Nothing else
changes.

**What was computed when the landmark file was first opened** (2026-12-18, 05:16
UTC, on Kush's Mac, from merged `main` 1fb90e2): the file's SHA-256; the list of
pair ids it holds; the number of landmarks per pair; and the initial landmark
distances (before any registration), pooled over all 27 pairs and over the 17
validation pairs. No test pair was registered, and no registration error,
spread, ICE, combined score or other uncertainty signal was computed. The only
analysis added after that time is the secondary review budget below, before any
test pair was registered.

## Amendment: header spacing of the L2R-LungCT pairs

Added on 2026-12-18, before any registration of a test pair, after a dry run of
the runner on two training pairs copied under test ids (no test landmark was
used). The loader required every image and mask to be 1 mm within 0.0001 mm. The
L2R-LungCT pairs' headers are not: test pairs 054 to 056 read 0.9983 to 1.0016 mm
(images) and 0.9989 to 1.0015 mm (masks), as does training pair 057, so the loader
would have refused all three and the run would have recorded them as failed. This
was found by reading the image headers only. The dataset's landmarks are voxel
indices and its own evaluation measures in voxels, which is why the loader check
above matches the paper to 0.0035 mm. The loader now accepts headers within
0.01 mm of 1 mm and sets every image and mask to exactly 1 mm, origin zero and
identity direction, so a landmark index is its millimetre position. The other 12
test pairs are exactly 1 mm and are unaffected.

The same dry run could not register in this Linux cloud container: elastix
(itk-elastix 0.25.4) crashed with a segmentation fault on full-size scans with and
without the lung mask. The tuning and the test run on Kush's Mac, where all 536
tuning registrations completed.

## Amendment: fixed review budget (secondary, 2026-12-18)

Added after the landmark file was opened for the loader check (05:16 UTC,
18 Dec) and before any test pair was registered or any landmark error computed.
It reads only the per-landmark records the frozen runner already writes, so it
changes no registration, score or primary rule. H1 stays the only new claim.

**Question.** If a reader can check one landmark in ten, does the combined score
point them to more of the large errors than the round-trip check alone?

**Rule.** In each pair the 10% of landmarks with the highest signal (rounded up;
ties broken by landmark order) are "reviewed". The outcome is the share of the
pair's landmarks with error above 3 mm that fall in the reviewed set. Pairs with
no landmark above 3 mm are left out and listed.

* **S1:** combined score minus ICE, median over pairs of the paired difference,
  same bootstrap as H1 (10,000 resamples, seed `BOOTSTRAP_SEED`), with a
  two-sided sign test. "Better" only if the 95% interval is above 0.
* **S2:** disagreement minus ICE, same rule.
* **Context:** the same at 2 mm and 5 mm; registrations used per signal (spread
  9, ICE and combined 18).

The 3 mm threshold and 10% budget were set here, before any error existed, and
are not tuned afterwards. With 15 pairs and 79 to 100 landmarks each, eight to ten landmarks
are reviewed per pair, so the outcome moves in steps and the interval is coarse;
a null result is reported as "not shown", not as no difference. Code:
`src/truemargin/review_budget.py`, called from `scripts/lung250_study.py analyze`.

## Record: a second tuning run in Actions (deviation, 2026-12-18)

While Part 1 ran on Kush's Mac, a second implementation of Part 1 ran in GitHub
Actions (run 50220281935; `src/truemargin/breathhold.py`,
`scripts/breathhold_tune.py`, `results/breathhold/tuning.json`). It is kept as a
record only. The frozen setting is the one above, merged first in #184.

The two runs disagree because the Actions run could not register with the lung
mask on Par0011: elastix stopped with an internal error on 65 of 66 pairs for
both masked Par0011 settings, so they were not eligible there, and it chose
Par0011 with the affine stage (median 5.27 mm). The Mac run completed all 536
registrations, masked ones included. On the settings both ran, the Actions
medians were close to the Mac ones (Par0049 6.45 against 6.43 mm; Par0011 5.41
against 5.34 mm). The masked Par0049 results were not (7.73 and 7.46 against 4.93
and 4.06 mm), so the Actions mask handling differs from the Mac's (for example
which stages get the mask, or the B-spline sampler with a mask), and its masked
numbers should not be read as evidence against the mask. Case 103 was missing in
Actions (malformed CorrField row) and kept by the Mac run, which dropped the row.

## Contrastive Discrepancy: exploratory only

Contrastive Discrepancy (CD; Li, Li et al., Medical Image Analysis 113:104210,
2026, doi 10.1016/j.media.2026.104210) chooses a registration setting per case
without labels. An amendment adding it as a pre-registered secondary arm (per-case
setting choice by CD against choice by ensemble disagreement, scored by landmark
error) was written on 2026-12-18 but reached `main` only after the landmark file
had been downloaded and its loader checks computed (#184 runner; no registration
or error was computed). It is therefore not part of this test. If CD is run on
these pairs, it is reported as an exploratory comparison added after the landmark
file was opened.
