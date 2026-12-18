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

## Amendment 1 (2026-12-18, before any Lung250M-4B image or landmark was downloaded)

**New comparator.** Contrastive Discrepancy (CD; Li, Li et al., Medical Image
Analysis 113:104210, 2026, doi 10.1016/j.media.2026.104210; code
github.com/MedAPT-group/ContrastiveDiscrepancy at commit d3beaf3) scores a
registration without labels: register the fixed image against the moving image
and against a copy scaled by 1.05 about its centre, then measure how far the two
results disagree. Its paper validates CD against TRE on DIR-Lab 4DCT and on
Lung250M-4B cases 114 to 123, which are 10 of our 15 fresh pairs, and uses it to
choose a hyperparameter per case. It is a case-level score, so it is compared with
our signals on the case-level task it was built for.

**CD on our backbone.** For a given elastix setting: register `F <- M` and
`F <- g M` (g = isotropic scaling by 1.05 about the image centre, the paper's
default), both with elastix random seed `RANDOM_SEED_BASE`. CD3 (the paper's
default) is the mean norm, over the fixed-image lung mask, of the field from a
third registration of the second warped image onto the first, with the same
setting. CD2 (mean absolute intensity difference of the two warped images over the
mask) is reported as context. Our code reimplements CD for elastix; their
registration model (GaussianDIR) is not run.

**H3 (secondary, per-case setting selection).** On each of the 15 fresh pairs, all
8 candidate settings are run. Each label-free selector picks one setting per case:

* **CD:** lowest CD3;
* **Disagreement:** lowest mean ensemble spread over the lung mask (nine-member
  offset ensemble, `OFFSETS_MM`);
* **Round-trip:** lowest mean inverse-consistency error over the lung mask;
* **Fixed:** the setting frozen from Part 1 for every case.

Score: mean landmark error of the chosen setting, per case. Primary comparison for
H3: CD against disagreement, median within-case difference in chosen-setting error
with the same case bootstrap. Also reported: each selector against Fixed, and the
oracle (best setting per case by landmark error) as a ceiling. Disagreement is
variance-only and may favour over-smooth settings; CD was designed to penalise
both. A win for CD is reported as such.

**Rank statement.** The write-up ranks our method against Ruggieri 2026, Tian
2026 and CD on what each can be compared on: landmark-level ranking for Tian and
Ruggieri (from our earlier same-case runs) and case-level setting selection for CD
(this test). H1 and H2 are unchanged.

**Data access.** Images, lung masks and CorrField points come from the dataset's
cloud folder; the landmark file comes from the dataset's GitHub repository and is
not fetched until the test code is merged. The code repository was read with the
landmark file excluded.

**Implementation note (no change to any setting).** Par0011 is the published
three-file pipeline: `Parameters.Par0011.affine.txt` (the affine stage),
`Parameters.Par0011.bspline1_s.txt` and `Parameters.Par0011.bspline2_s.txt` (the
B-spline stage), at the pinned ElastixModelZoo commit. When the lung mask is on,
it is the fixed-image mask for every stage. With itk-elastix 0.25.4 the bending
energy penalty in the Par0011 B-spline files crashes on several threads, so any
setting with those files runs on one thread; results do not depend on the thread
count beyond elastix's own random sampling, which is seeded. A setting that fails
on more than 10% of the development pairs is not eligible.

## Amendment 2 (2026-12-18, before the landmark file was downloaded)

**Loader check.** The dataset paper reports only a pooled initial error over its
17 validation pairs (14.02 mm, supplement Table 3), not per-pair values, and two
of those pairs (EMPIRE10) are not used here, so the per-pair comparison planned
above is not possible. Instead: (a) the landmark file shares the CorrField
convention (fixed `i j k` then moving `i j k`, 1 mm voxel indices, x first;
`evaluation/evaluate.py` of the dataset repository), which was checked on a
training pair (mean CorrField error 14.0 mm before and 4.0 mm after Par0049;
19.2 mm with the axes swapped); (b) the pooled initial error of our 15 pairs is
reported next to 14.02 mm; (c) the frozen setting must lower the mean landmark
error in at least 13 of the 15 pairs, otherwise the analysis stops and the
orientation is checked before anything is reported.

**Implementation.** Landmark file: `evaluation/lms_validation.pth` at dataset
commit `53598ca`, accepted only if its git blob id is `e613ac2...`. Case-level
spread and round-trip error (H3) are means over lung-mask voxels of the fixed
image, every second voxel per axis on the 2 mm grid. Every setting runs the
nine-member ensemble in both directions on every pair (240 jobs); forward jobs
also run CD.

## Tuning result and Amendment 3 (2026-12-18, before the landmark file was downloaded)

Tuning run 50220281935 on the Lung250M-4B training pairs
(`results/breathhold/tuning.json`). 66 of 67 pairs were scored; pair 103 is
missing because its CorrField file in the dataset is malformed (a number written
as `75.6-`), so it could not be read. Median per-pair mean CorrField error:

| Setting | mm |
|---|---|
| par0011+affine (**frozen**) | 5.27 |
| par0011 | 5.41 |
| par0049+affine | 6.10 |
| par0049 | 6.45 |
| par0049+affine+mask | 7.46 |
| par0049+mask | 7.73 |
| par0011+mask, par0011+affine+mask | not eligible: elastix stopped with an internal error on 65 of 66 pairs |

Initial (unregistered) median error and per-subset results are in the file; the
same setting won on both subsets. The lung mask made every Par0049 setting worse.

**Amendment 3.** The H3 rule as written skips a pair if any setting failed on it,
which would skip every pair because the two masked Par0011 settings fail almost
always. H3 therefore chooses among the six settings that were eligible in tuning
(at most 10% failed pairs, the same rule that chose the frozen setting); a pair is
left out of H3 only if one of those six fails on it. The two ineligible settings
are not run on the fresh pairs (180 jobs instead of 240). Nothing else changes.
