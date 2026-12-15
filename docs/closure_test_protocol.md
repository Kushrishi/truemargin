# Closure test (Baarda-style): protocol

**Status: frozen before any abdomen or liver landmark error was seen**, together
with `scripts/closure_test.py`, its test and
`results/closure_test/development.json`. The abdomen and liver run
(49440826587) was still going and had no results branch.

## Idea

Survey networks are checked by going around a loop: the measurements should
close, and Baarda's data snooping (Baarda 1968, *A testing procedure for use in
geodetic networks*, Netherlands Geodetic Commission, Publications on Geodesy
2(5), doi:10.54419/t8w4sg) tests each misclosure against the precision the
adjustment claims, at a fixed false-alarm rate. TrueMargin has a loop at every
landmark: register forward, then back. The inverse-consistency error `c` is the
misclosure, and the ensemble spread `sigma` (per-component RMS) is the claimed
precision of each direction.

Taking the two directions as equally precise and independent, each component of
`c` has variance `2 sigma^2` under the claim, so `T = |c|^2 / (2 sigma^2)` is
chi-square with 3 degrees of freedom. A landmark is **flagged** when `T`
exceeds the 0.999 quantile (16.27; Baarda's alpha = 0.001). The minimal
detectable misclosure (internal reliability, 80% power) is `sigma *
sqrt(2 lambda0)` with `lambda0 = 21.55`. A flag means: here the error bar's own
precision claim is contradicted by the data.

The test uses only quantities already in every record (spread and ICE); no
landmark enters it.

## Prior work checked

A search on 2026-12-15 (web, Crossref) found Gass, Székely and Goksel,
"Detection and correction of inconsistency-based errors in non-rigid
registration", SPIE Medical Imaging 2014 (doi:10.1117/12.2042757), which
estimates error fields from consistency over image triplets by least squares,
without a hypothesis test, and inverse consistency used as a raw error
surrogate in many DIR QA papers. No use of a Baarda-style test, or of ICE
standardised by an ensemble's stated precision, was found. That search does not
prove none exists, and the claim will be worded that way.

## Development on lung (now fixed)

Elastix lung records (Lung-DIR-QA and POPI, primary reading, 34 cases with
ICE), `development.json`:

* Flagged landmarks had 2.3 times the median error of unflagged ones in the same
  case (log ratio 0.83 [0.50, 0.95]; flagged worse in 27 of 29 cases).
* An error bar of 14.94 × sigma (the pooled lung 90% quantile of error / sigma)
  held 16 points more often at unflagged than at flagged landmarks (median
  difference 0.16 [0.06, 0.24]).
* The share of flagged landmarks in a case tracked its mean error (rho 0.65
  [0.37, 0.82]). **The raw case median ICE tracked it better (rho 0.91).** So the
  test is not offered as a better detector of bad registrations than ICE; its
  use is landmark-level: saying where the error bar should not be trusted.
* Fixed from lung for the test: the error-bar factor 14.94, and a case share
  threshold of 0.209 (Youden's index for cases with mean error above 5 mm:
  11 of 11 found, 3 false flags).

Nothing was tuned: alpha, power and the variance model were set from the survey
convention before the lung numbers were computed.

## Test (abdomen and liver)

Every complete abdomen and liver elastix record with ICE; abdomen primary
reading; liver primary reading, with the two sensitivity readings reported next
to it.

* **Primary**, per cohort: the per-case log ratio of median error, flagged over
  unflagged (cases with at least 5 of each), median with the frozen case
  bootstrap. Claimed only if the interval excludes zero.
* **Secondary:** coverage of the lung-fixed error bar at unflagged minus flagged
  landmarks; case flagged share against case mean error (Spearman, case
  bootstrap) next to case median ICE; detection of cases with mean error above
  5 mm with the lung threshold (not assessable if there are none).
* Reported whatever the result, in the result document and, if it holds, in the
  MIUA draft.

Command: `python scripts/closure_test.py test --lung
results/closure_test/development.json --target
results/abdomen_liver_elastix/cases --out results/closure_test/abdomen_liver.json`.
