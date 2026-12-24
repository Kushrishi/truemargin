# Abdomen, second method: ConvexAdam is better, not yet good

Run on 2026-12-23 under `docs/abdomen_second_family_plan.md`, from commit `aa7e1ba`,
merged before any patient image was registered. The 15 abdomen tuning cases only. No
held-out case was used. All 60 registrations and 8 repeats completed at the first
attempt, and the selection ran once.

**The first attempt failed, and that still stands.** Eight elastix settings reached
7.12 mm at best, a 24.7% gain over the lung setting where the plan asked for 30%
(`docs/abdomen_good_step1_result.md`).

Median over the 15 cases of the mean landmark error, in mm:

| Setting | Error | Below the lung setting (9.45) |
| --- | --- | --- |
| Search 48 mm | **3.85** | 59% |
| Search 72 mm | 4.04 | 57% |
| Search 48 mm, organ masks | 7.31 | 23% |
| Search 72 mm, organ masks | 7.42 | 22% |

**Outcome: "better, not yet good".** The chosen setting is the package default: 48 mm
search, no masks. It passes the unchanged 30% rule and misses the 3.0 mm bar.

* Lower error than the lung setting, and than the best elastix setting, in 15 of 15
  cases.
* 3 of 15 cases are at or under 3 mm. The range is 1.56 to 7.81 mm.
* The three worst elastix cases improved most: case 5 from 25.5 to 3.9 mm, case 13
  from 30.8 to 5.2 mm, case 18 from 30.2 to 4.4 mm.
* Organ masks made ConvexAdam worse in all 15 cases.

**Repeats are close but not identical.** Two runs of the chosen setting differ by a
median of 0.01 mm or less, and by up to 1.7 mm at single points, probably because of
how the graphics card orders its sums. Elastix runs were identical.

## What this does and does not show

* Twelve settings from two methods were compared on the same 15 cases, so 3.85 mm is
  optimistic. The second method was chosen after the first one failed.
* The landmarks had been used in earlier tests.
* It says nothing yet about whether disagreement ranks error on abdomen. That needs
  the held-out half, under a separate plan merged first. Any claim from it would be
  about "better, not yet good" registrations.

Files: `results/abdomen_good/second_family.json` (selection, repeats, one record per
registration) and `results/abdomen_good/second_family/jobs.jsonl`.
