# Abdomen, held-out test: does disagreement rank error with ConvexAdam?

Written on 2026-12-23, after ConvexAdam passed the development gate
(`docs/abdomen_second_family_result.md`) and before any held-out case has been
registered with it. It freezes when it is merged. These 15 cases can be used for this
question once.

**Registration label: "better, not yet good".** The chosen setting reached 3.85 mm on
the tuning half: 59% below the lung setting, above the 3.0 mm bar. Every sentence about
this result carries that label and says that 3.85 mm is optimistic, because twelve settings
were compared on those cases. If the held-out median error is above 6.62 mm (the
tuning bar), the label is not supported there, and the result says "better on the tuning
cases, not on the held-out cases" instead. The code sets this from the held-out error.

## What has been seen before

* **The landmarks are not fresh.** All 30 abdomen cases, including these 15, were
  registered and scored with the elastix lung setting
  (`docs/abdomen_liver_elastix_result.md`) and with uniGradICON (the size-matched
  test). Those results are public and were known: disagreement ranked error there, with
  a median rho of 0.67 over the cases that completed.
* **No held-out abdomen case was used** in step 1, in choosing ConvexAdam or in choosing
  its setting. The split was fixed by patient on 2026-12-18.
* The 15 cases are 15 different patients. **Twelve of them are the same CT scan pairs as
  liver test cases** (`ABD_TO_LIVER`), whose result is known
  (`docs/abdomen_good_step2_result.md`). Only cases 2, 23 and 26 are not. Landmarks and
  registrations differ, the scans do not. Abdomen is never presented as independent of
  liver, or as a second confirmation.
* ConvexAdam is the second method tried on abdomen. The first failed its gate.
* So a pass is expected rather than surprising: with worse registrations, 25 of 27
  abdomen cases were positive.

So the evidence level is: re-used test landmarks, new registrations, method and setting
chosen on other patients.

## Run

* ConvexAdam 0.2.0 exactly as in `docs/abdomen_second_family_plan.md`, setting
  `convexadam-hw4` (48 mm search, no masks, package defaults), fixed as `TEST_SETTING` in
  `src/truemargin/abdomen_convexadam.py`.
* The ensemble is TrueMargin's own: nine members, the moving image shifted by the
  unchanged offsets `OFFSETS_MM` (up to 2 mm per axis), each offset taken out of its field
  afterwards. Mean field and spread use the unchanged code.
* **One difference from elastix.** ConvexAdam has no image origin, so the shift is made by
  linear resampling. That blurs each member slightly differently, and some of the spread
  will come from it. See "Blur control".
* Forward and reverse, then the unchanged scoring code: 270 registrations. The blur arm,
  forward only, adds 135.

**Checked before freezing, on tuning cases 1 and 7, reading no landmark**
(`results/abdomen_good/heldout/check.json`): all members completed, the median spread is
0.67 and 0.69 mm, and it changes by about 0.001 mm when the whole ensemble is run again.
The spread is not repeat noise from the graphics card.

**Memory.** One random volume the size of the largest held-out case, taken from image
headers only, was run before freezing: 3.7 GB of the 15.9 GB on the graphics card
(`results/abdomen_good/heldout/memory.json`).

## Blur control, on the 15 tuning cases

*Added on 2026-12-23 after a separate statistics review, and committed before the control
ran.* The offsets are fractions of a voxel on this grid, so every member is blurred by a
different amount and none is unblurred. Spread caused by blur could rank error for a
reason that has nothing to do with registration.

Three forward ensembles run on the tuning cases and are scored on their landmarks:

* **offset:** the planned ensemble;
* **blur:** the image is shifted by each offset and back again. It is not displaced but is
  interpolated twice, so this overstates the blur in the planned ensemble;
* **whole voxel:** the offsets rounded to whole voxels, displaced but not blurred. For
  information only.

The rule, fixed now, compares median rho across the cases both arms complete:

* **blur below half of offset:** the method is called an "offset ensemble";
* **blur at least half of offset:** it is called an "offset-and-resampling ensemble" in
  every claim, and the blur arm also runs on the held-out cases as a fixed secondary;
* **blur equal to or above offset, or offset at or below 0:** the held-out run waits, and
  this plan is reconsidered first.

The planned ensemble stays the main test in the first two branches, whichever arm ranks
best. No arm is chosen for its rho.

**Result, 2026-12-23** (rule committed as `77db7bb`, run from that commit;
`results/abdomen_good/heldout/blur_control.json`). All 15 cases completed in each arm.

| Arm | Median rho (95% interval) | Positive | Median spread, range over cases |
| --- | --- | --- | --- |
| offset | 0.70 (0.66 to 0.75) | 15 of 15 | 0.58 to 0.87 mm |
| blur | 0.61 (0.57 to 0.62) | 15 of 15 | 0.16 to 0.45 mm |
| whole voxel | 0.67 (0.62 to 0.71) | 15 of 15 | 0.63 to 0.95 mm |

Blur is 86% of offset, so the **second branch** applies. The method is called an
"offset-and-resampling ensemble" in every claim, and the blur arm runs on the held-out
cases as a fixed secondary: its median rho, and the planned rho minus the blur rho per
case with a 95% interval. It has no threshold and cannot change H1.

What this suggests, on tuning cases only: resampling alone makes this method disagree with
itself in the places where it is wrong. Displacement without blur ranks error about as
well, so blur is not the only cause. A pass on H1 would show that small changes to the
input reveal unreliable places. It would not show that shifting the image is what matters.

## Main test (H1)

Within a case, does disagreement rank landmark error? Spearman rho per case, primary
landmark reading.

**Pass** needs all of these:

* a two-sided sign test with p < 0.025 over all 15 cases, with a majority positive. That
  is 13 or more of 15 positive (p = 0.007; 12 of 15 gives p = 0.035);
* the 97.5% bootstrap interval of the median rho above 0 (10,000 resamples, seed
  20261219);
* at most one of the 15 cases unassessable.

**Fail**, at most one case unassessable and either: the median rho is 0 or below, or 7 or
fewer of 15 cases are positive.

**Not established:** everything else. That includes 8 to 12 positive cases with a median
above 0, and two or more unassessable cases whatever the others show.

**Error rate.** The first plan has one family of two organ tests, at 0.05 in total. Liver
was tested at 0.025 and passed (p = 0.00002). Abdomen is tested at the other 0.025, so the
family stays at or under 0.05 even without Holm's step. Holm would now allow 0.05 for
abdomen. The stricter value is kept because abdomen was closed in Amendment 2 of the
first plan and reopened after a failed method. Choosing a second method does not add to this,
because it was chosen on other patients. No other test here can support a pass.

**Power.** If each case is independently positive with probability q, the chance of 13 or
more out of 15 is:

| q | 0.95 | 0.90 | 0.85 | 0.80 | 0.70 |
| --- | --- | --- | --- | --- | --- |
| 15 assessable | 96% | 82% | 60% | 40% | 13% |
| 14 assessable | 85% | 58% | 36% | 20% | 5% |

Drawing 15 cases from the liver result (20 of 21 positive) and applying the interval rule
as well passes 97% of the time; with every rho lowered by 0.3 it passes 65%. The test can
find an effect like liver's. It can miss a weaker one, so "not established" is not
evidence of no effect.

## Unassessable cases and failures

* **A direction fails** if any of its nine members raises an error, gives non-finite
  values or has a mean displacement larger than the image diagonal. A member is not
  retried, tuned or replaced.
* **A job that ends without a record** (crash, lack of memory, restart) is run once more
  unchanged. If that also leaves none, the direction counts as failed.
* **A case is unassessable for H1** if its forward direction failed, if fewer than four
  landmarks have both an error and a spread, or if rho is undefined. It stays in the 15
  and counts as not positive.
* A failed blur arm does not affect H1. That case is left out of the blur secondary only.
* A failed reverse direction does not affect H1 or H2. That case is left out of H3 and the
  review budget, and the count is reported.
* A badly registered case is not a failure. It stays in every test and is listed with its
  error.

## Other planned results, none of which can turn H1 into a pass

* **H2:** rho now minus rho at the lung setting on the same cases. "Holds up" needs the
  95% interval of the median difference above -0.15. Case 26 did not complete at the lung
  setting, so this has at most 14 cases. The method, the use of masks and the way members
  are shifted all change at once, so H2 cannot be read as "the ranking holds up when
  registration improves". It only says whether this whole pipeline ranks about as well as
  the earlier one.
* **H3:** the combined score (weight 0.4) against disagreement and against the round-trip
  check.
* Rho in cases at or under 3 mm; the review budget; coverage of the lung-fitted 90%
  radius; error before and after; the share of landmarks under 1.5 mm; the two other
  landmark readings (dropped in Amendment 1); every case listed.
* H2 and the cases at or under 3 mm are reported beside H1, not after it, because a pass
  on H1 alone would say little that is new.

## What is reported in each branch

* **Pass:** "On 15 held-out abdomen cases with better, not yet good, registrations,
  disagreement within an offset-and-resampling ensemble ranked landmark error." With the evidence level above, the label rule and
  the shared scans.
* **Fail:** disagreement did not rank error on abdomen with this method. The earlier
  lung-setting result is then reported next to it, not instead of it.
* **Not established:** said in those words, with the count and the interval.

In every branch the failed first method is reported, no further method or setting is run
on these cases for this question, and the abdomen investigation ends.

    python scripts/abdomen_heldout_test.py run --root ROOT --step1-root STEP1
    python scripts/abdomen_heldout_test.py analyze --root ROOT \
        --out results/abdomen_good/heldout.json

`run` refuses to start before this is merged and prints no error or ranking. `analyze`
refuses to start until every job has ended, and refuses to overwrite its result.

## Amendment 1 (2026-12-23): abdomen has one landmark reading

Written after all 60 jobs had ended (no failures) and before any held-out outcome was
seen. `analyze` stopped with an error before it printed or wrote a result. It asked for
the two extra landmark readings that liver has. Abdomen was only ever scored with the
primary reading, because the earlier protocol found no doubt about it
(`docs/abdomen_liver_elastix_protocol.md`). Naming two extra readings in this plan was a
mistake, and the made-up test records had them, so the tests missed it.

`analyze` now uses the readings that exist for abdomen. The registrations, the scores, H1
and its rule, and every other planned result are unchanged.
