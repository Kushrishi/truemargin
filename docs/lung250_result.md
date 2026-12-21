# Breath-hold lungs, fresh test on Lung250M-4B: not shown

**19 December 2026.** Plan: [breathhold_elastix_protocol.md](breathhold_elastix_protocol.md)
(Part 2, with its amendments). Setting frozen in #184 (Par0011, affine stage, fixed
lung mask). The combined score's weight (0.4 disagreement, 0.6 round trip) was fixed
on Lung-DIR-QA in #178. Run once on a private machine from `main` at `31b5799`
(merge of #186). The run record was corrected: it first read 1fb90e2, the commit at the loader check.
The original value is kept as `source_sha_as_written`; the registrations and the
analysis ran from `31b5799`.

| Pre-set question, 15 of 15 pairs | Median within-case difference in Spearman correlation (95% interval) | Answer |
| --- | --- | --- |
| H1: combined score against disagreement alone | -0.008 (-0.020 to 0.033), better in 6 of 15 | not shown |
| H2: combined score against the round trip alone | +0.031 (-0.008 to 0.051), better in 11 of 15 (sign test p = 0.12) | not shown |

Median within-case correlation: combined 0.477, disagreement 0.473, round trip 0.450.

## What this means

The combined score was not shown to rank landmark error better than disagreement
alone. It was not shown to beat the round trip alone either, so the COPDgene result
(combined better than the round trip, +0.088) did not repeat on these pairs.

The combined score has now been run on two fresh sets, DIR-Lab COPDgene and
Lung250M-4B. In neither was it shown to rank error better than disagreement alone
(COPDgene -0.002, Lung250M-4B -0.008). With elastix it needs the reverse registrations as
well (18 in all against 9), so adding the round trip, which doubles the registrations, was not shown
to add to disagreement alone. This is the first pre-set failure of "combined beats disagreement"
as a primary question. On COPDgene it was a secondary question and was also not
shown.

## Scan groups (descriptive)

| Group | Pairs | Combined minus disagreement | Combined minus round trip |
| --- | ---: | --- | --- |
| Inhale and exhale (054 to 056, 094, 097) | 5 | -0.016 (-0.050 to 0.104) | -0.008 (-0.058 to 0.147), 2 of 5 |
| NLST follow-up (114 to 123) | 10 | +0.001 (-0.020 to 0.035) | +0.037 (0.023 to 0.051), 9 of 10 |

The group split was fixed in the plan but no test was set on it. On the ten
follow-up pairs the combined score ranked error better than the round trip; on the
five inhale-exhale pairs it did not. Five pairs cannot settle that difference.

## Review budget (secondary, not pre-registered)

Added after the landmark file was opened (05:16 UTC, 18 December) and before any
test pair was registered. Share of landmarks with error over 3 mm caught in each
pair's top 10% by score:

| Score | Median share caught |
| --- | ---: |
| Combined | 0.348 |
| Disagreement | 0.348 |
| Round trip | 0.333 |

S1 combined minus round trip: +0.024 (0.000 to 0.059), better in 8 of 15. The
interval touches zero, so S1 does not meet its rule. S2 disagreement minus round
trip: 0.000 (0.000 to 0.043). The 2 mm and 5 mm thresholds are in the result file
as context only.

## Registration accuracy (context)

Mean landmark error 2.91 mm after registration (SD 0.75, 0.7 quantile 3.05), from
14.38 mm before (Learn2Reg aggregation: per-pair mean, then mean, SD and 0.7
quantile). The dataset paper's validation table ranks registration methods on these
pairs; it ranks warps, not error estimates.

## Rank against published work

No published uncertainty or error-estimation method has been run on Lung250M-4B, so
there is no same-data comparator for H1 and H2. Learn2Reg scores registration
accuracy only. Tian et al. 2026 and Ruggieri et al. 2026 were compared on other
cohorts: second of three on ranking against Tian as shipped; against Ruggieri, first on
ranking (0.62 against 0.21 on lung) and second on calibration error.

## Deviations, all made before any test pair was registered

1. Loader check scope: pooled over the 17 validation pairs, not all 27 in the file.
2. Header spacing: L2R-LungCT pairs 054 to 056 read on the 1 mm voxel grid.
3. A second tuning run in Actions is kept as a record only; the frozen setting is #184's.
4. Contrastive Discrepancy is exploratory only (added after the landmark file was
   opened) and was not run.
5. Review budget (S1, S2): added after the landmark file was opened and before any
   test pair was registered. It is not pre-registered. H1 and H2 are unaffected.

Missing pairs: none.

## Next step

Disagreement alone stays the default ranker; the combined score is not
recommended for elastix, where it doubles the registrations for no shown gain. "Combined beats disagreement" is now a stated limit, not an open question: two
pre-set tests (COPDgene, secondary; Lung250M-4B, primary) showed no gain, and no new
data or method is planned for it, so it will not be tested again. The Lung250M-4B
pairs are spent for confirmatory use.

## Limits

15 pairs from three sources and two scan groups; per-group numbers are descriptive.
One registration setting. Landmarks from the dataset's annotators. Not clinical
validation.

Numbers: [`results/breathhold/lung250.json`](../results/breathhold/lung250.json),
run record [`lung250_RUN.json`](../results/breathhold/lung250_RUN.json).
