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
