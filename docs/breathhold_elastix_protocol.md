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
