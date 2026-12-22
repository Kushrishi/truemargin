# Error-radius width at matched 90% coverage: protocol

**Status: fixed before any width or coverage below was computed.** Written 22
December 2026 with `scripts/radius_width_compare.py` and its tests. Exploratory:
every case here has been examined before (evidence level 3, re-used data).

## Question

Earlier tests ranked error (Spearman) and scored calibration (LECE). Neither says
how wide a radius each error bar needs to cover 90% of landmark errors. A
signal that ranks well should need narrower radii where the registration is
good and wider ones where it is not, so at the same coverage its radii should
be narrower on average than a constant's. This test measures that directly
(gap R3, outside-review finding F17).

## Data

* Lung-DIR-QA, the 29 cases with a complete record in
  `results/open_lung_elastix/cases` (frozen nine-member elastix, Par0049) and
  a sigma_h record in `results/ruggieri_head_to_head/sigma_h`, primary reading,
  every landmark with finite values for all arms (no 10 mm filter).
* POPI (5 cases): same, reported per arm only (too few cases for intervals).
* Not used now: Abdominal-DIR-QA and Liver-DIR-QA. Their held-out half belongs
  to the abdomen registration study (`docs/abdomen_good_registration_protocol.md`),
  whose step 2 is not yet frozen. They are added only after that study reports,
  as a separate exploratory run.

No new registration is run and no image is read.

## Arms

Signal per landmark: `spread` (our nine-member disagreement, mm), `sigma_h`
(Ruggieri et al. 2026, reimplemented, stored), `constant` (1 everywhere),
`ice` (round trip, secondary).

## Matched coverage (primary)

For each arm one scale `c` is chosen on all cases: the smallest `c` such that
the mean over cases of each case's coverage (share of landmarks with 3-D error
at most `c x signal`) reaches 0.90. Equal weight per case, as in
`hierarchical_conformal`. Every arm then covers 90% by construction, so widths
are compared at the same coverage. This is an in-sample, one-parameter fit per
arm, the same for every arm.

Width of a case = mean radius over its landmarks (mm). Comparison between two
arms = per-case log ratio of widths; summary = median over cases, with a case
bootstrap 95% interval (10,000 resamples, seed 20261222, `c` refitted inside each
resample).

* **W1:** spread against constant. Spread is narrower if the interval is
  entirely below 0.
* **W2:** spread against sigma_h, two-sided.

Two comparisons: each is claimed only if its 97.5% interval (Bonferroni) also
excludes 0. Both intervals are reported.

## Deployable check (secondary)

The same five folds over cases as the Ruggieri test (`kfold_splits`, seed 42).
On each training fold, the hierarchical conformal threshold at 0.90
(`hierarchical_conformal_threshold` on `error / signal`). On the held-out
fold, radius = threshold x signal. Reported per arm: out-of-fold mean-over-cases
coverage and median case width. A landmark with zero signal and nonzero error
has an infinite score, as in the frozen M6 rule.

## Also reported

ICE against spread and constant (same rule, descriptive); the share of
landmarks with zero radius per arm; per-case widths in the result file.

## Reading

* W1 shown: the disagreement radius is narrower than a constant at the same
  coverage on these lung cases. It is not shown on new data.
* W1 not shown: say so, next to the ranking result (0.61). A radius that
  ranks well but is no narrower than a constant is no better as an error bar.
* W2 either way: state it as width at matched coverage, never as overall
  "better calibrated". Ruggieri et al.'s own metric (LECE) stays reported
  separately (`docs/ruggieri_head_to_head_result.md`).

No result here changes any frozen protocol, and the run is done once.
