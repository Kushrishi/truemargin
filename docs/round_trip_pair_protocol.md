# Protocol: is one forward-reverse pair enough for the round trip?

Frozen on 2026-12-18, before any single-pair round-trip value was computed. The
code that computes and compares them is in the same commit.

## Why

The elastix study (`docs/open_lung_elastix_protocol.md`) found no established
difference in within-case ranking between nine-member ensemble disagreement and
the round-trip (inverse-consistency, ICE) error. In that study ICE was computed
from the **mean** of nine forward and the **mean** of nine reverse registrations
(`scripts/open_lung_run_case.py`, `_ice_per_landmark(forward.u_mean,
reverse.u_mean, ...)`), so it cost 18 registrations. Earlier wording that the round
trip is a "cheap" or "simpler" alternative to an ensemble was therefore never
tested. A user who wants a round trip without an ensemble runs one forward and one
reverse registration. This test asks whether that pair ranks error as well as the
nine-member ensemble does.

## Data and what is not fresh

Lung-DIR-QA, the 29 cases with a complete elastix record in
`results/open_lung_elastix/cases` (case 28 has no complete forward ensemble and is
not used). These data are not fresh: disagreement and ensemble-mean ICE were
scored on them in December 2026. What is new is the single-pair round trip, which
has never been computed on any case. The result is development evidence, not a
fresh-data test, and is reported as such.

## Registration

Member 0 of the existing ensemble, exactly as the ensemble ran it: Par0049 at the
pinned commit and SHA-256, itk-elastix 0.25.4, four threads, the 2 mm grid and the
same pre-alignment, `OFFSETS_MM[0]` as the initial offset and elastix seed
`RANDOM_SEED_BASE`. One forward registration (fixed = image 1) and one reverse
(fixed = image 2), via `run_elastix_ensemble(..., members=1)`.

**Reproduction gate.** For each case and direction, the new member's mean
displacement magnitude must match `member_mean_displacement_mm[0]` in the
existing record within 0.05 mm, and every landmark's initial error must match the
record within 1e-5 mm. A case that fails either check is reported and left out of
the analysis; if more than 3 cases fail, the run is reported as not reproducing
the ensemble and no verdict is drawn.

## Signals and targets, per landmark (primary landmark reading)

* `ice_pair`: round-trip error of member 0 forward and member 0 reverse, computed
  with the unchanged `score_case` code.
* `error_pair`: landmark error under member 0's forward field (what a single-pair
  user gets).
* From the existing record: `spread` (nine-member disagreement), `ice_mean`
  (ensemble-mean round trip) and `error_mean` (error under the ensemble mean).

Within-case Spearman rho with `case_metrics` from `truemargin.open_lung`, on the
landmarks where both the signal and the target are finite.

## Questions and decision rules

Median over cases of the paired difference in rho; 95% case bootstrap with
`bootstrap_median_interval` (10,000 replicates, seed 20261213).

* **H1 (primary, non-inferiority).** rho(`ice_pair`, `error_pair`) minus
  rho(`spread`, `error_mean`): each workflow's signal against its own result's
  error. The pair is **non-inferior** if the lower bound is above **-0.10**. If the
  lower bound is above 0 it also **ranks better**. If the upper bound is below
  -0.10 it is **worse**. Otherwise the result is **inconclusive**.
* **H2.** rho(`ice_pair`, `error_mean`) minus rho(`spread`, `error_mean`): the same
  target for both. Same rule.
* **H3.** rho(`ice_pair`, `error_mean`) minus rho(`ice_mean`, `error_mean`): what
  is lost by not averaging. Reported with its interval only.
* **Context.** Median case mean error of `error_pair` and `error_mean`; blind
  spots; cases favouring each side; two-sided sign test for H1.

**Margin.** 0.10 in rho is about one sixth of the median disagreement rho on these
cases (0.61), and less than half the gap by which disagreement beat image residual
(0.25). It was chosen before any single-pair value existed.

**Power** (written before the run, from the 29 existing per-case differences
between disagreement and ensemble-mean ICE, SD 0.157, recentred): with the true
median difference at 0 or above, H1 is met in about 99% of resamples; at -0.02
about 99%; at -0.04 about 72%. The same check at a 0.05 margin gave 57% at 0,
which is why 0.05 was not used.

**What will be claimed.** Only if H1 is met: "on Lung-DIR-QA with elastix, one
forward-reverse pair ranked landmark error no worse than nine-member disagreement,
within 0.10 in rho". Two registrations against nine is then the cost statement.
Nothing is claimed for uniGradICON, where one network call already gives both
directions, or for other cohorts.

## Figure case (chosen before the run)

The paper's CT-slice figure uses the Lung-DIR-QA case whose elastix disagreement
rho is the median of the 29: **case 24** (rho 0.612). The same job reruns its
nine-member forward ensemble with the unchanged code and saves one coronal slice,
at the median landmark row, of the fixed image and of the disagreement map, and
every landmark within 4 mm of that slice with its error and disagreement from the
existing record. The figure shows one case and supports no claim on its own.

## Execution

`.github/workflows/round-trip-pair-study.yml`, triggered by a push to branch
`round-trip-pair-study`. Per-case records go to `results/round_trip_pair/cases`,
the comparison to `results/round_trip_pair/compare.json` (by
`scripts/round_trip_pair_compare.py`), the figure data to
`results/round_trip_pair/figure_case24.npz`, all pushed to a results branch.
