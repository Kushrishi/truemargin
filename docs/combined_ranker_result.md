# Result: spread plus round-trip combined ranker on DIR-Lab COPDgene

**Date:** 2026-12-16. **Protocol:** [combined_ranker_protocol.md](combined_ranker_protocol.md),
ranker frozen in #178 and loader with packet hashes in #179, both merged before
any packet member was opened. **Run:** private machine, source `9c138c3`, first
member read 14:28 UTC, analysis run once at 18:09 UTC. 10 of 10 cases, 20 of 20
registrations, no exclusions, no restarts. Files:
[copdgene.json](../results/combined_ranker/copdgene.json),
[copdgene_RUN.json](../results/combined_ranker/copdgene_RUN.json). They hold
per-case summaries only, no coordinates.

**Data:** DIR-Lab COPDgene (Castillo et al. 2013, Phys Med Biol 58:2861-2877,
doi 10.1088/0031-9155/58/9/2861). 10 patients with chronic obstructive
pulmonary disease, breath-hold CT at full inhale and full exhale, 300 expert
landmark pairs each (3,000 in all). Exhale fixed, inhale moving, the unchanged
elastix nine-member ensemble of the DIR-Lab 4DCT study.

**Loader check:** the per-case mean landmark distance before registration
(12.6 to 30.1 mm, mean 23.4) matches the values published for these cases in
Castillo et al. 2013 to 0.01 mm in every case, so the image and landmark
convention is read as intended.

## Primary (pre-set)

| Median within-case Spearman rho, 10 cases | Value |
| --- | --- |
| Combined ranker (0.4 × spread rank + 0.6 × round-trip rank) | 0.39 |
| Round trip (ICE) alone | 0.34 |
| Spread alone | 0.31 |
| **Combined minus ICE** | **+0.088 (95% CI 0.019 to 0.114), better in 8 of 10: passed** |
| Combined minus spread | −0.002 (−0.12 to 0.11), 5 of 10: no established difference |
| Spread minus ICE (secondary) | +0.096 (−0.079 to 0.208): no established difference |

The pre-set primary passed: the interval for combined minus ICE is above zero.
The two-sided sign test (8 of 10) gives p = 0.11, so the case count alone does
not make it convincing; the bootstrap interval is the frozen test. The combined
ranker was **not** shown better than spread alone. The fair one-line reading is
"better than the round-trip check alone", not "better than either signal".

Spread was positive in all 10 cases. In copd4 and copd10 the round-trip check
ranked error backwards (rho −0.17 and −0.15), and the combined score fell to
about zero there.

## Context: the registration was poor

Mean landmark error after registration was **11.5 mm** (23.4 mm before). The
lung settings were not tuned for breath-hold inhale to exhale, and the protocol
fixed that they would not be. Published methods built for this data reach about
1 mm, so these rankings describe a weak registration. Ranking quality is
lower than on 4DCT (spread 0.57 there, 0.31 here).

## What this changes

* On the four expert-landmark sets so far, round trip and spread are close, and
  neither wins everywhere. A fixed rank mix, chosen on lung only, beat the round
  trip on fresh COPDgene cases. It did not beat spread.
* Power was stated before the test: about 0.9 if the gain matched lung, 0.2 if
  it matched abdomen. The observed gain (+0.088) is larger than either.
* Limits: 10 cases from one centre; poor registration; weight chosen on another
  dataset; 4DCT per-landmark values were never used.
