# Liver, step 2 result: disagreement still ranks error at the better setting

Run on 2026-12-22 and 23 under `docs/abdomen_good_registration_protocol.md` and its
Amendments 1 and 2, from commit `08d8a9c`, merged before any test-half landmark was
read for this step. Test half only: 21 liver cases from 18 patients, the setting
step 1 chose (Par0011, affine stage, liver mask), nine members, both directions. The
analysis ran once, as merged.

**What kind of evidence this is.** The landmarks had been used in two earlier tests.
The registrations are new and the setting was chosen on other patients.

## Main test (H1): passed

Within a case, landmarks where the nine registrations disagree more have larger
errors.

| | Result | Needed |
| --- | --- | --- |
| Median Spearman rho | 0.66 | above 0 |
| 97.5% interval | 0.46 to 0.77 | above 0 |
| Cases with rho above 0 | 20 of 21, p = 0.00002 | p < 0.025 |
| Cases that could not be assessed | 0 | at most 2 |

One value per patient gives 0.64 (95% interval 0.49 to 0.75, 18 patients). The two
other landmark readings give 0.73 and 0.66, positive in 21 of 21 cases each.

## Were the registrations good? In about half the cases

The median case error fell from 28.0 mm before registration to 2.99 mm, against
1.83 mm on the tuning half. With the lung setting it was 7.21 mm on these cases. The
new setting is better in 16 of 21 cases.

* 11 of 21 cases are at or under 3 mm. In those, fixed in the plan as a secondary
  result, the median rho is 0.62 (95% interval 0.44 to 0.74), positive in 10 of 11.
* The other ten are not good registrations. Five are far off: case 38 (230 mm),
  case 2 (146 mm), case 32 (24 mm), case 40 (20 mm) and case 14 (16 mm). Cases 2 and
  38 end further apart than they started. These five are also the cases where the new
  setting does worse than the lung setting.

So the claim is that the ranking holds at a setting that is good for the median case,
and in the 11 cases that are registered well. It is not that liver CT is now
registered reliably.

## Other planned tests

* **H2, does the ranking hold up against the lung setting? Yes, by the plan's rule.**
  The median change in rho is +0.25 (95% interval -0.10 to 0.33), and the interval had
  to stay above -0.15. It does not show an improvement: rho rose in 14 of 21 cases
  (p = 0.19).
* **H3, is the combined score better? Not shown.** Against disagreement alone: +0.04
  (-0.04 to 0.08). Against the round-trip check alone: +0.07 (-0.01 to 0.12). 19 cases.
* **Review budget (top 10% of landmarks, errors above 3 mm). No difference shown**
  between disagreement, the round-trip check and the combined score. They catch a
  median of 32%, 23% and 25% of the large errors. 19 cases.
* **The error radius fitted on lung does not carry over.** It aims to cover 90% of
  errors and covers 77% (95% interval 66 to 87%), as low as 18% in one case.
* 45% of landmarks have an error under 1.5 mm, close to the landmark placement error.
  Ranking among those is partly noise.

## Failures

All 42 jobs reached their end and none was restarted. Two reverse registrations failed
and were not rerun, as the plan says:

* **Case 32:** TotalSegmentator found no liver in the second scan, so there was no
  mask.
* **Case 2:** elastix stopped with an error in all nine members, within seconds. The
  cause was not established. The two scans start 136 mm apart, which may be why.

Both cases count in H1 and H2, which need the forward direction only. They are missing
from H3 and the review budget, which is why those have 19 cases.

## Limits

* The landmarks are not fresh, and were placed with help from registration software.
* 21 cases from one dataset, one registration method, no clinical outcome.
* Abdomen is not covered: it stopped at step 1.

Files: `results/abdomen_good/step2.json` (all tests and per-case values) and
`results/abdomen_good/step2/` (case records, mask and registration records, every job
with its exit code). The displacement fields are not in the repository.
