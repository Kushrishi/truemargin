# Abdomen: one more registration family (draft, not frozen, not run)

Drafted on 2026-12-22, after step 1 of `docs/abdomen_good_registration_protocol.md`
stopped abdomen: the best of eight elastix settings reached a median of 7.12 mm on
the 15 tuning cases, against a bar of 3.0 mm. That result stands. This is a second,
separate attempt with a different method on the same tuning half. It freezes when
merged; nothing here has been run.

## Why another method, and why this one

Before registration, the three worst tuning cases (5, 13, 18) are 21 to 37 mm
apart on average, and all eight settings were chosen from one family: elastix,
which moves downhill from its starting point. Large abdominal shifts are a likely
weak point of that approach. A fair second attempt should search widely before it
refines.

**ConvexAdam** (Siebert, Hansen and Heinrich; Learn2Reg 2021) does that: a discrete
search over displacements, then gradient refinement. The Learn2Reg overview
(arXiv 2112.04489) reports it first on the Abdomen CT-CT and MR-CT tasks. It is
training-free with MIND features, so it brings no training data that could overlap
with these cases. Apache-2.0, version 0.2.0, repository commit `b229e52`.

Not chosen: uniGradICON, already run here without refinement (median 11.6 mm on
abdomen); trained Learn2Reg entries, whose training scans may overlap with public
abdominal scans in this set.

## Candidates, four settings

Published defaults (`mind_r` 1, `mind_d` 2, `grid_sp` 6, `lambda_weight` 1.25,
`selected_niter` 80, `grid_sp_adam` 2, inverse consistency on), on the same 2 mm
grid, varying only:

* search half-width `disp_hw`: 4 (default, 48 mm) or 6 (72 mm);
* organ masks from step 0, both images: off or on.

One registration per case, forward, no offset: 60 registrations.

## Rules, unchanged from step 1

* Data: the 15 tuning abdomen cases only. No test-half landmark is read.
* Score: median over cases of the mean landmark error. A setting that fails on
  more than 10% of cases is out. Ties within 0.1 mm go to the cheaper setting
  (smaller search, then no mask).
* Good: at most 3.0 mm. Better: at most 6.62 mm, which is 30% below the lung
  setting's 9.45 mm on these cases. Otherwise stop.
* Repeatability: abdomen 1 and 7 are run twice and the fields compared, before
  any error is computed. If they are not identical, the size of the difference is
  reported with the result.

## What each outcome means

* **Good or better:** the setting is frozen, and a separate plan for the test half
  is written and merged before it runs. That plan must build an ensemble for this
  method, because the nine-member elastix ensemble does not carry over.
* **Stop:** abdomen registration is reported as a limit. No third family is tried
  on these 15 cases.

Either way the report says that twelve settings from two families were tried on
the same 15 cases, so the chosen setting's error is optimistic.

## Needs before freezing

* Kush's yes to install `convexAdam` 0.2.0 in its own environment, reusing the
  torch build already on the machine. No cost.
* A runner, tested on synthetic volumes only. The axis order and units of the
  returned field must be checked against a known shift.
* The graphics card, after the current jobs. Compute time is unknown until the
  first run; it is not expected to be the limit.
