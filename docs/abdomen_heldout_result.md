# Abdomen, held-out result: disagreement ranks error, with limits

Run on 2026-12-23 under `docs/abdomen_heldout_plan.md`, from commit `3cec0a5`, merged
after a separate statistics review and before any held-out case was registered with this
method. 15 held-out cases from 15 patients. All 60 jobs ended at the first attempt. The
tests were applied once, after Amendment 1 fixed an error that had stopped the analysis
before it showed a result.

**What this may be called.** On 15 held-out abdomen cases with better, not yet good,
registrations, disagreement within an offset-and-resampling ensemble ranked landmark
error.

**What kind of evidence this is.**

* The landmarks had been used in two earlier tests, with other registrations.
* Twelve of the 15 cases are the same CT scan pairs as liver test cases. This is not
  independent confirmation of the liver result.
* A pass was expected: with worse registrations, 25 of 27 abdomen cases were positive.
* ConvexAdam was the second method tried. The first, elastix, failed its gate (7.12 mm, a
  24.7% gain where 30% was needed).

## Main test (H1): passed

| | Result | Needed |
| --- | --- | --- |
| Median Spearman rho | 0.63 | above 0 |
| 97.5% interval | 0.49 to 0.78 | above 0 |
| Cases with rho above 0 | 14 of 15, p = 0.001 | 13 or more, p < 0.025 |
| Cases that could not be assessed | 0 | at most 1 |

## Reported beside it

* **H2, does this pipeline rank as well as the lung setting? Not established.** The median
  change in rho is -0.02 (95% interval -0.153 to 0.37, 14 cases). The interval had to stay
  above -0.15 and just misses. Rho rose in 6 of 14 cases. Better registration did not
  bring better ranking here.
* **Cases at or under 3 mm: only 5 of 15.** Median rho 0.54 (95% interval 0.41 to 0.78),
  positive in all five.

## Registration

The median case error fell from 31.5 mm before registration to 3.63 mm (3.85 mm on the
tuning cases, which was optimistic after twelve settings but close). That is under the
6.62 mm bar, so the label "better, not yet good" holds. It is lower than with the lung
setting in 12 of 14 cases.

**Three cases failed badly:** case 16 (104 mm), case 30 (90 mm) and case 2 (15 mm). In
cases 16 and 30 the lung setting was also far off, and closer. They start more than 100 mm
apart, beyond the 48 mm search. Case 30 is the one case where disagreement did not rank
error (rho -0.01).

## Blur control on the held-out cases

Resampling without any shift also ranks error: median rho 0.56 (95% interval 0.43 to
0.68), positive in 15 of 15. The planned ensemble ranks better by a median of 0.10 (0.01 to
0.18), in 13 of 15 cases. Most of the signal is there with very small changes to the image.
What the test supports is that this method gives unstable answers where it is wrong, not
that shifting the image is what matters.

## Other planned results

* **H3.** The combined score is not better than disagreement alone (median difference
  0.00, -0.04 to 0.04). It is better than the round-trip check alone (+0.06, 0.03 to 0.07,
  15 of 15 cases). On liver it was not shown to beat either.
* **Median rho** is 0.63 for disagreement, 0.66 for the round-trip check and 0.69 for the
  combined score.
* **Review budget (top 10% of landmarks, errors above 3 mm). No difference shown.** The
  three signals catch a median of 29%, 27% and 29% of the large errors.
* **The error radius fitted on lung does not carry over.** It aims at 90% and covers 70%
  (95% interval 54 to 83%). In one case it covers none.
* 35% of landmarks have an error under 1.5 mm, close to the landmark placement error.

## What this closes

The abdomen investigation ends here, as planned. No further method or setting is run on
these cases for this question.

Files: `results/abdomen_good/heldout.json` (all tests and per-case values) and
`results/abdomen_good/heldout/` (case, registration and blur records, the checks made
before freezing, every job with its exit code).
