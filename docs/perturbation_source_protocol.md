# Which perturbation makes the elastix disagreement? Protocol

Written on 2026-12-24 and frozen when it is merged. Nothing below has been run.
Revised before freezing after an internal review
(`truemargin/perturbation-source-plan-review-2026-12-24.md` in the project files):
member 0, the offset limit, lost jobs, outcome wording, an own-error sensitivity,
the reproduction tolerance and what the test can detect.

Correction on 2026-12-24, before any value existed: the first run (51513690679)
stopped in every job before loading a case, because the runner called
`prepare_case` under the wrong name. Only that call was fixed; nothing in this
protocol changed, and the study was started again from the fixed commit.
No seed-only or offset-only registration has been computed on any case.

## Question

Every member of the elastix ensemble changes two things at once: the initial
translation offset (`OFFSETS_MM[k]`, uniform in ±2 mm per axis) and the elastix random
seed (`RANDOM_SEED_BASE + k`). Par0049 uses a `RandomCoordinate` sampler with 2,000
points drawn anew at every iteration, so the seed changes which image points drive the
optimiser. No run so far separates the two. Is the within-case ranking of landmark
error carried by the offset, by the seed, or by either one alone?

The offset moves the moving image's origin before registration
(`elastix_backbone.register_member`); the image is not resampled first, and elastix
interpolates the moving image at sub-voxel positions in every arm. So the offset arm
is a change of starting point. The abdomen blur-only result came from ConvexAdam
members that resample the image and does not carry over to this question.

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

Sokooti perturbs every B-spline coefficient, not one global translation, so our
offset arm is related to `stdT` but is not the same perturbation.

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

That is 27 registrations per case and 783 in all. `OFFSETS_MM[0]` is not zero, so
`planned` and `offset_only` share member 0 exactly, while `seed_only` shares no member
with `planned`. This slightly favours `offset_only` on the common target and is
reported as a limit. `planned` is rerun rather than read from the saved records, so
the three arms come from one workflow run with one pinned install.
Exact reproduction of all nine members was never checked before. The rerun counts as
reproduced when every member's mean displacement is within 0.05 mm of the saved record
in every case (the round-trip study's tolerance); the landmark spread gaps are
reported beside it. If it is not reproduced, the comparison still uses the rerun (all
arms from one run), the rerun's median rho is reported beside the saved 0.61, and the
mismatch is raised at once as a reproducibility question for the paper's main lung
result, not only for this study.

A member that raises an error or fails the ensemble's member rule makes that arm
incomplete for the case; it is not retried or replaced. A job that ends with no record
at all (a refused download, a runner shutdown, the time limit) is different: it says
nothing about the registration. Such a job tries once more inside the job after ten
minutes if its first attempt left no record, and failed jobs get one unchanged rerun
of the workflow's failed jobs. These retries depend only on whether a record exists,
never on any value. The comparison runs only when all 87 jobs have succeeded, or on
that one rerun, where a job still without a record counts its case as lost. It never
overwrites an existing comparison. A case enters the comparison only if all three
arms are complete. If more than 3 of the 29 cases drop out, no verdict is drawn and
the result is "not established".

## Signals and target

Per landmark, primary landmark reading, from the unchanged `score_case` code:

* the spread of each arm (`spread_planned`, `spread_seed`, `spread_offset`);
* one common target: the error under the `planned` arm's mean field.

The common target keeps the comparison about the signal: all three spreads rank the
same errors. It favours `planned`: its mean field carries both sources of variation
and its spread measures both, while each single arm measures one. D below is
therefore expected at or below zero, "ranks better" is unlikely, and "about as well"
is tested against that handicap. Each arm's spread against its own mean field's error
is a fixed sensitivity analysis under the same rule (below).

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

Sensitivity, fixed now: the same differences and the same verdict function, with each
arm's spread against its own mean field's error. If the primary and sensitivity
verdicts differ for either arm, both are reported and no claim is made about which
perturbation carries the ranking.

What the test can detect (the internal review's sketch from the 29 saved paired differences in
`results/round_trip_pair/compare.json`, recentred, 97.5% interval): with case-to-case
scatter like round trip minus disagreement, "about as well" is reached 98%, 96%, 77%
and 19% of the time for a true median D of 0, −0.03, −0.05 and −0.08; with scatter
like the single pair minus disagreement, 66%, 23%, 21% and 5%. "Worse" needs a true D
near −0.15 (47 to 60%) or −0.20 (98%). A true deficit between −0.05 and −0.15 will
mostly end "not established".

Also reported, with no verdict: the median over cases of each arm's median landmark
spread (how large each perturbation's disagreement is; an arm under 0.01 mm is
flagged as giving almost no disagreement); the within-case Spearman
between each single-source spread and the planned spread; D_seed − D_offset with its
95% interval; and each arm against its own error.

## What the paper will say under each outcome

Every sentence carries "on Lung-DIR-QA development cases, elastix only".

* **Both rank about as well** (`neither_alone_shown_worse`): "Neither random-seed
  changes alone nor start-offset changes alone were shown to rank landmark error
  worse than both together by more than 0.10." The method is described as a
  perturbation ensemble, and nothing implies the offsets matter. This is consistent
  with the reading that the method gives unstable answers where it is wrong, for these
  two perturbations.
* **Seed about as well, offset worse** (`mainly_seed`): "Varying the random seed alone
  ranked error about as well as the full ensemble; varying the start offset alone
  ranked it worse." Only then is the method described as mainly a sampling-variation
  ensemble, with Kybic (2010) as the nearest prior idea.
* **Offset about as well, seed worse** (`mainly_offset`): the mirror sentence; the
  method is described as mainly a start-offset ensemble, related to Sokooti's `stdT`.
* **One about as well, the other not established**: "Varying the [seed / offset] alone
  ranked error about as well as the full ensemble; for the [offset / seed] alone this
  was not established." No sentence says which source carries the ranking.
* **Both rank worse** (`each_alone_ranks_worse`): "Each perturbation alone ranked
  error worse than both together." The two sources are named together as the method.
* **One ranks worse and the other is not established**: the worse arm is reported in
  those words; no sentence says the other source carries the ranking.
* **Primary and sensitivity disagree** (`targets_disagree_no_mechanism_claim`): both
  sets of verdicts are reported; no claim about which perturbation matters.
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
branch `perturbation-source-study`, or by hand, and refuses to start unless this
protocol and its code match `main`. Per-case records go to
`results/perturbation_source/cases`, and the comparison to
`results/perturbation_source/compare.json` (`scripts/perturbation_source_compare.py`),
committed to that branch. The `overall` field of `compare.json` names which outcome
below applies. About 87 jobs and roughly 60 to 70 runner hours, which costs nothing on
this public repository.

    python scripts/perturbation_source_case.py run --case case1 --arm seed_only --out cases
    python scripts/perturbation_source_compare.py --cases cases --out compare.json
