# Result: one forward-reverse pair against nine-member disagreement

Plan: [round_trip_pair_protocol.md](round_trip_pair_protocol.md), frozen in commit
9ff8f87 before any single-pair value existed. Run 50264293354 (source commit
9ff8f87, three attempts). Numbers: `results/round_trip_pair/compare.json`.

## Deviations

Lung-DIR-QA downloads from Zenodo were refused (HTTP 403) for 4 cases in attempt 1
and for case 12 again in attempt 2. Only the failed jobs were rerun, with the same
commit. Partial records written by the first two attempts were deleted from the
branch before each rerun (commits 959a218 and 5eb3b88), so the final records and
comparison come from one complete set. No code or rule changed.

## Reproduction

All 29 cases reproduced the existing ensemble's member 0 exactly: the largest
difference in mean displacement magnitude was 0.000 mm (tolerance 0.05 mm), and
every landmark's initial error matched. A registration took a median of 176 s on
four threads.

## Result (29 Lung-DIR-QA cases, elastix)

| Question | Median difference in rho (95% CI) | First better | Verdict |
|---|---|---|---|
| **H1 (primary):** pair round trip vs its own error, minus disagreement vs ensemble error | +0.007 (-0.015 to 0.032) | 17 of 29 (sign test p = 0.46) | **Non-inferior** (margin 0.10) |
| H2: pair round trip vs ensemble error, minus disagreement | -0.041 (-0.117 to 0.001) | 10 of 29 | Inconclusive |
| H3: pair round trip vs ensemble error, minus ensemble round trip | -0.038 (-0.073 to -0.033) | 3 of 29 | The averaged round trip ranks the ensemble's error better |

Median within-case rho: pair round trip against its own error 0.642;
disagreement 0.612; ensemble round trip 0.673; pair round trip against the
ensemble's error 0.587.

Context: median case mean error 3.59 mm with the single registration and 3.32 mm
with the ensemble mean. Blind spots (high error, low signal): 423 for the pair,
330 for disagreement.

## How this reads under the fixed rules

* H1 is met. On Lung-DIR-QA with elastix, one forward-reverse pair ranked its own
  landmark error no worse than nine-member disagreement ranked the ensemble's,
  within 0.10 in rho. That is two registrations against nine.
* It is not shown to rank better (the interval includes 0), and it is not
  equivalent in every respect: the single registration was a little less accurate
  and had more blind spots.
* As a stand-in for the ensemble's error (H2) the pair is inconclusive, and
  averaging nine round trips ranks that error better than one (H3).
* These cases were already used for the ensemble study, so this is development
  evidence. The question was new, the data were not. Nothing is claimed for
  other cohorts or for uniGradICON.
