# Size-matched test: offset ensemble against the equivariance translation family

**Status: frozen before any abdomen or liver case was registered with
uniGradICON.** This file, `src/truemargin/size_matched.py`,
`scripts/size_matched_equivariance_case.py`, `scripts/size_matched_compare.py`,
their tests (`tests/test_size_matched_equivariance.py`) and the workflow
`.github/workflows/size-matched-equivariance-study.yml` are merged before the
workflow is run. Any later change to a frozen choice is a deviation and is
reported next to the result it affects.

## Why this study

On the 30 Lung-DIR-QA cases, the translation arm of Tian, Hu and Iglesias
(NeurIPS 2026; arXiv 2509.23355) ranked uniGradICON's landmark error better than
TrueMargin's nine-member offset ensemble: median within-case rho difference
+0.035 (95% CI 0.027 to 0.044), better in 27 of 30 cases
([result](open_lung_equivariance_result.md)). TrueMargin ranks second of three
there.

A translation by `d` is the offset member `v = -d`, so the two arms are one
family. The gap can only come from:

* **member count**: 50 against 9;
* **range**: up to 1% of the grid per axis (about 2 to 5 mm on a 2 mm grid)
  against 2 mm per axis.

This study separates the two on cases neither ensemble has seen, and asks
whether the lung gap holds there.

## What was looked at before freezing

* The lung result above (the reason for the study).
* The abdomen and liver results of the elastix study
  ([result](abdomen_liver_elastix_result.md)): a different registration, so its
  per-case values are not this study's outcomes. uniGradICON has never been run
  on these cases.
* Synthetic arrays only, in the tests. No abdomen or liver image was registered
  with the network and no landmark error was computed with it.

## Data

Abdominal-DIR-QA (`abd`, Zenodo 14362785) and Liver-DIR-QA (`liv`, Zenodo
13738577), every case the frozen listing rule of the elastix study accepts
(`open_abdomen.cases_from_listing`). Images, grid, prealignment, Hounsfield
shift, landmark readings and scoring are those studies' code, unchanged
(`open_lung_run_case.prepare_case` and `score_case`). Abdomen landmarks have one
reading (zero-based). Liver has the primary reading and two sensitivity
readings, because its convention was not confirmed.

## Ensembles

All use `unigradicon==1.0.6` with the checked weights, no instance optimisation,
forward direction only, the baseline member rule, and the unchanged blockwise
mean and spread (`sigma = sqrt(tr S / 3)`, `1/N`).

* `translation50`: the published translation arm, unchanged
  (`equivariance.perturbation("translation", k)`, `U(-1%, +1%)` of the grid size
  per axis, 50 members).
* `offset50`: TrueMargin's offset rule at 50 members. Members 0 to 8 are the nine
  frozen offsets (`elastix_backbone.OFFSETS_MM`); members 9 to 49 are drawn
  `U(-2, 2)` mm per axis with `default_rng([20261216, 2, k])`, a stream neither
  published arm uses.
* `offset9`: the first nine members of `offset50`, which are exactly the frozen
  nine-member ensemble. It needs no extra registrations. It is complete when
  those nine members pass, whatever happens to members 9 to 49.

A case counts for an ensemble only when every member of that ensemble passes.

## Outcomes

Per-case Spearman rho of each ensemble's spread against its own landmark error
and per-case mean error; median paired difference (second minus first), the
frozen case bootstrap 95% interval (10,000 replicates), count of cases where the
second is better, two-sided sign test (`scripts/size_matched_compare.py`).

* **Primary:** ranking, `translation50` minus `offset50`, abdomen and liver
  pooled, primary reading of each. This is the size-matched comparison: same
  member count, same family, only the range differs.
  A verdict is claimed only if its interval excludes zero **and** the pooled
  comparison gives the same verdict with liver under each sensitivity reading.
  Otherwise the result is "no established difference".
* **Secondary:**
  * `offset50` minus `offset9`: the effect of member count at TrueMargin's range.
  * `translation50` minus `offset9`: whether the lung gap holds on unseen organs.
  * Accuracy (mean error) differences for every pair; each cohort alone; each
    liver reading alone.

### How the result will be read (fixed now)

* Primary not established and `offset50` beats `offset9`: the lung gap was
  member count. TrueMargin can close it by running more members at its own range.
* Primary favours `translation50`: the wider range helps at equal count.
  The method page then says so, and the range is a candidate for a later frozen
  change, tested on fresh cases.
* Primary favours `offset50`: TrueMargin's range is better at equal count.
* In every case the rank against the published method is stated from
  `translation50` minus `offset9` (the configuration each side actually ships).

### Planning note

On the 30 lung cases the interval for the translation-minus-offset9 difference
was about 0.017 wide. This study pools up to 70 cases, so a difference of about
0.01 in median rho is the smallest that can be expected to be resolved. A
smaller true difference would be reported as not established.

## Known limits, fixed now

* uniGradICON registers these organs without instance optimisation; its
  accuracy here is unknown and is reported as context.
* Liver readings are unconfirmed (see Data); the primary needs agreement under
  all three.
* Forward direction only, as in the published method, so no round-trip values.
* The B-spline arm is not run: it did not beat the offset ensemble on the lung
  cases and was less accurate.
* 140 jobs of 50 registrations, about 35 minutes each on hosted runners. A case
  lost to a runner shutdown is rerun once; the record of the attempt is kept.

## Run

Dispatch `size-matched-equivariance-study.yml` with `cases=all` and
`arms=translation50,offset50` after merge. Records go to the branch
`size-matched-equivariance-results-<run>-<attempt>`; the result document is
written from those files only.
