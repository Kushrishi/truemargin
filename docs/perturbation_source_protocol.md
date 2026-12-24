# Which perturbation makes the elastix disagreement? Protocol

Written on 2026-12-24 and frozen when it is merged. Nothing below has been run.
No seed-only or offset-only registration has been computed on any case.

## Question

Every member of the elastix ensemble changes two things at once: the initial
translation offset (`OFFSETS_MM[k]`, uniform in ±2 mm per axis) and the elastix random
seed (`RANDOM_SEED_BASE + k`). Par0049 uses a `RandomCoordinate` sampler with 2,000
points drawn anew at every iteration, so the seed changes which image points drive the
optimiser. No run so far separates the two. Is the within-case ranking of landmark
error carried by the offset, by the seed, or by either one alone?

Known limit: shifting the moving image's origin changes both where the optimiser
starts and where the moving image is interpolated. On abdomen, a blur-only control
showed the interpolation part alone already ranks error (0.56 against 0.63). This
study does not split the offset arm further; "offset" below means both together.

## Evidence level

Lung-DIR-QA, the 29 cases whose elastix ensemble record is complete
(`results/open_lung_elastix/summary.json`). These landmarks have been read many times.
This is development evidence on one cohort, one method (elastix Par0049) and one
direction, and is reported that way. It says nothing about uniGradICON, ConvexAdam or
other data.

## Prior work checked before writing

* Sokooti et al. (MICCAI 2016; Medical Image Analysis 56, 2019, arXiv 1905.07624)
  build `stdT` from 20 registrations, each starting from offsets drawn uniformly in
  ±2 mm and added to every B-spline coefficient. Par0049 is their parameter file.
  From the arXiv text, they do not separate the offsets from the sampler's randomness,
  and they report `stdT` only as an input to a regression forest, not as a ranking on
  its own.
* Hub, Kessler and Karger (IEEE TMI 2009) perturb the B-spline grid and recompute the
  local intensity difference. We know this only through Sokooti's description; the
  paper itself was not read.
* Kybic (IEEE TIP 2010) resamples the image points of the similarity measure by
  bootstrap. That is close to varying the sampler seed.

We found no study that compares seed-only and offset-only ensembles on expert
landmarks. That is not proof none exists, so the paper will not call this new.

## Arms

Three nine-member ensembles per case, forward only (fixed = image 1), each run fresh
with the same software as the saved ensemble: Par0049 at the pinned commit and
SHA-256, itk-elastix 0.25.4, four threads, the 2 mm grid and the same pre-alignment.
Each case and arm is its own job (87 jobs), because one planned ensemble took up to
3.1 hours on these runners and three would not fit the 6-hour job limit.

| Arm | Member k offset | Member k elastix seed |
| --- | --- | --- |
| `planned` | `OFFSETS_MM[k]` | `RANDOM_SEED_BASE + k` |
| `seed_only` | 0 | `RANDOM_SEED_BASE + k` |
| `offset_only` | `OFFSETS_MM[k]` | `RANDOM_SEED_BASE` |

That is 27 registrations per case and 783 in all. Member 0 is the same in all three
arms by construction. `planned` is rerun rather than read from the saved records, so
the three arms come from one workflow run with one pinned install.
Whether the rerun matches the saved ensemble is reported (largest difference in
member mean displacement, and the median landmark spread difference) but is not a gate.
Exact reproduction of all nine members was never checked before.

A member that raises an error or fails the ensemble's member rule makes that arm
incomplete for the case; it is not retried or replaced. A case enters the comparison
only if all three arms are complete. If more than 3 of the 29 cases drop out, no
verdict is drawn and the result is "not established".

## Signals and target

Per landmark, primary landmark reading, from the unchanged `score_case` code:

* the spread of each arm (`spread_planned`, `spread_seed`, `spread_offset`);
* one common target: the error under the `planned` arm's mean field.

The common target keeps the comparison about the signal: all three spreads rank the
same errors. Each arm's spread against its own mean field's error is reported as a
secondary result.

Within-case Spearman rho of each spread with the target, on landmarks where both are
finite, with `open_lung.case_metrics`. If an arm's spread is the same for every
landmark of a case, rho is undefined and counts as 0 (it ranks nothing).

## Primary comparison and decision rule

Two paired differences per case: D_seed = rho(seed_only) − rho(planned), and
D_offset = rho(offset_only) − rho(planned). For each, the median over cases with a
percentile case-bootstrap interval (10,000 resamples of cases, seed 20261224). The
verdict uses the **97.5% interval** (two comparisons, Bonferroni); the 95% interval
is reported too. Positive D means the single-source spread ranked error better.

Margin: 0.10, the margin used in the single-pair round-trip test, which is about a
sixth of the elastix ensemble's median rho on these 29 cases (0.61).

For each arm, in this order:

* **ranks better:** lower end above 0 (this also meets "about as well");
* **ranks about as well:** lower end of the 97.5% interval above −0.10;
* **ranks worse:** upper end below −0.10;
* **not established:** anything else.

Also reported, with no verdict: the median over cases of each arm's median landmark
spread (how large each perturbation's disagreement is; an arm under 0.01 mm is
flagged as giving almost no disagreement); the within-case Spearman
between each single-source spread and the planned spread; D_seed − D_offset with its
95% interval; and each arm against its own error.

## What the paper will say under each outcome

Every sentence carries "on Lung-DIR-QA development cases, elastix only".

* **Both rank about as well:** "Disagreement from random-seed changes alone, or from
  start-offset changes alone, ranked landmark error about as well as both together.
  The ranking does not depend on which small perturbation is used." The method is
  then described as a perturbation ensemble, and nothing implies the offsets matter.
  This supports the reading that the method gives unstable answers where it is
  wrong, under small perturbations generally.
* **Only seed_only ranks about as well:** "Varying the random seed alone ranked error
  about as well as the full ensemble; varying the start offset alone was [worse /
  not established]." The method is described as mainly a sampling-variation ensemble,
  and Kybic (2010) is cited as the nearest prior idea.
* **Only offset_only ranks about as well:** the mirror sentence. The method is
  described as mainly a start-offset ensemble, close to Sokooti's `stdT`.
* **Both rank worse:** "Each perturbation alone ranked error worse than both
  together." The two sources are named together as the method.
* **One ranks worse and the other is not established:** the worse arm is reported in
  those words; no sentence says the other source carries the ranking.
* **Not established** (for an arm, or because more than 3 cases dropped out): said in
  those words, with the interval. No claim is made about which perturbation matters.

In every outcome the paper keeps saying no signal here is new, and the rerun's
match to the saved ensemble is reported. If the rerun planned arm does not match the
saved records, the paper says so and uses the rerun for this comparison only; the
earlier lung results are not replaced.

## Running

On public-repo GitHub Actions, like the earlier Lung-DIR-QA elastix and round-trip
studies, because the data are open and those runs completed there.
`.github/workflows/perturbation-source-study.yml` runs only on a push of that file to
branch `perturbation-source-study`, or by hand. Per-case records go to
`results/perturbation_source/cases`, and the comparison to
`results/perturbation_source/compare.json` (`scripts/perturbation_source_compare.py`),
committed to that branch. The `overall` field of `compare.json` names which outcome
below applies. About 87 jobs and roughly 60 to 70 runner hours, which costs nothing on
this public repository.

    python scripts/perturbation_source_case.py run --case case1 --arm seed_only --out cases
    python scripts/perturbation_source_compare.py --cases cases --out compare.json
