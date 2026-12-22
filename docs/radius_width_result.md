# Error-radius width at matched 90% coverage: result

**22 December 2026.** Plan: [radius_width_protocol.md](radius_width_protocol.md),
committed in 43ef525 before anything was computed. Run once from that plan on
stored records (no registration, no image read). Exploratory: every case has
been examined before. Numbers: [`results/radius_width/lung.json`](../results/radius_width/lung.json).

This is a width question, not a ranking or calibration question. Ranking
(Spearman) and calibration error (LECE) are reported elsewhere and are not
restated here as width.

## Primary: Lung-DIR-QA, 29 cases, 36,941 landmarks

Each error bar is scaled once so that, averaged over cases, 90% of landmark
errors fall inside its radius. Width = mean radius in a case.

| Error bar | Median case width at 90% coverage |
| --- | ---: |
| Disagreement (nine elastix registrations) | 9.7 mm |
| Round trip (ICE) | 10.2 mm |
| Ruggieri et al. 2026, sigma_h (reimplemented) | 14.3 mm |
| Constant | 15.3 mm |

| Pre-set comparison | Width ratio, median over cases (95% interval) | Cases narrower | Answer |
| --- | --- | ---: | --- |
| W1: disagreement against constant | 0.64 (0.48 to 0.78) | 23 of 29 | Narrower (97.5% interval also below 1) |
| W2: disagreement against sigma_h | 0.70 (0.53 to 0.83) | 24 of 29 | Narrower (97.5% interval also below 1) |

At the same coverage, the disagreement radius was about a third narrower than a
constant and about 30% narrower than Ruggieri et al.'s error bar on these lung
cases.

Round trip, descriptive: 0.67 of the constant's width (0.43 to 1.14), and 1.39
times disagreement's (0.89 to 1.77). Neither interval excludes 1.

## Deployable check (secondary)

Fitted on four folds of cases and applied to the fifth (hierarchical conformal,
90%), every arm over-covered (mean case coverage 0.93 to 0.94). Median case
width: disagreement 13.0 mm, round trip 14.1, sigma_h 19.6, constant 21.0. The
order is the same as above.

## POPI (5 cases, descriptive)

At matched coverage the widths were close and the order differed: sigma_h 3.3 mm,
constant 3.4, disagreement 3.7, round trip 4.6. The registration was accurate
there (median error about 1.4 mm), so little was left for any signal to sort.
With five cases the conformal threshold is infinite (the reserved mass 1/5
exceeds 10%), so no deployable width is given.

## What this adds, and what it does not

* Ranking, calibration and width now line up for the lung cases. Disagreement
  ranks error better than sigma_h (0.62 against 0.21). Their LECE was not
  separable on lung. At matched coverage disagreement needs narrower radii.
* The widths are large (about 10 to 15 mm) because the Lung-DIR-QA errors have
  long tails with this registration. A narrower radius is still a 90% radius of
  about a centimetre in a typical case.
* The scale is fitted on the same cases (one number per arm, the same for every
  arm). The deployable check, fitted on other cases, gives the same order.
* It does not show the result on new data, or on abdomen and liver. Those are
  held back until the abdomen registration study reports (its held-out half
  must stay unopened).
* The POPI cases point the other way, on five well-registered cases.

## Changes after the plan was committed

The first run wrote infinite widths for POPI as `Infinity`, which is not valid
JSON. The output now writes `null` there, and adds the width ratio's interval in
ratio form. Both runs gave identical numbers. Nothing else changed.
