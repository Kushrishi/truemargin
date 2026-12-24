# Does our Ruggieri sigma_h match their released code? Protocol

Written on 2026-12-24, before their code has been run on any input. Frozen when
merged. Kush approved running their released implementation on 24 Dec 2026. Revised
before freezing after an internal review
(`truemargin/ruggieri-code-check-plan-review-2026-12-24.md` in the project files).

Amended on 2026-12-24 by `docs/ruggieri_code_check_amendment_1.md` (the saved fields
had expired; the inputs are regenerated with the original study code). The text below
is unchanged.

## Question

`src/truemargin/ruggieri_sigma.py` reimplements the error bar of Ruggieri, Bianchi,
Naccarato and Ruggieri (Phys. Med. Biol. 71(22):225018, 2026) from their code, which
was read but never run. The head-to-head in `docs/ruggieri_head_to_head_protocol.md`
used that reimplementation. On identical inputs, does their released code give the
same sigma_h, and do their calibration and LECE functions give the same numbers as
ours?

This is implementation verification only. A match shows our version is faithful to
their code. It says nothing about which error bar is better, and a mismatch is not
evidence against either method.

## Their code

* Source: github.com/ruruggi/dir-uncertainty, tag `v1.0.0`, commit
  `796f2f6d8012ea13ab0aedb4f8ad7d4e8cea3a21` (the two later commits change only
  `CITATION.cff` and `README.md`). The workflow checks out that commit and refuses
  any other.
* Licence: Apache 2.0 (`LICENSE`, `NOTICE`; parts derived from Smolders et al.'s
  DIRUncertainty, MIT). Running it is allowed. None of their code is copied into this
  repository; it is cloned at run time on the runner.
* Functions used: `sigma_body_local` in `scripts/C04_sigma_h/conventions_check.py`
  (with its defaults: w 0.7, no clip of R, Jacobian clipped at its 95th percentile,
  alpha 1, MIND-SSC radius 1 dilation 2), `_estimate_body_mask` and
  `gradient_magnitude_central` in `lib/runner.py`, `fit_c_grid` in
  `lib/validation/calibrate.py`, `compute_lece` in `lib/validation/lece.py`, and
  scikit-learn's `KFold(5, shuffle=True, random_state=42)` as their `kfold_calibrate`
  uses it. In their repository, `scripts/C04_sigma_h/q22_recompute_sigma_BL.py` calls
  `sigma_body_local` with these defaults and `_estimate_body_mask` on float32 arrays to
  rebuild their tables; we call it the same way.
* Dependencies: their `requirements.txt` pins, without the registration engines,
  which this check does not use (antspyx, itk, itk-elastix, convexAdam, uniGradICON,
  icon_registration), and with the CPU build of torch 2.0.1 instead of their CUDA
  build: Python 3.11, numpy 1.26.4, scipy 1.15.3, pandas 3.0.1, scikit-image 0.26.0,
  scikit-learn 1.8.0, pydicom 3.0.1, nibabel 5.4.2, pynrrd 1.1.3, MedPy 0.5.2,
  SimpleITK 2.5.3, matplotlib 3.10.8, pillow 12.0.0. They ran on a GPU; CPU float32
  can differ from GPU float32 in the last digits, which the tolerance allows for.
* Safety: we read every module these functions import. Their `runner.py` can start
  subprocesses, but only inside functions this check does not call. The job runs in
  its own virtual environment, with read-only repository permissions and no secrets.

## Cases and inputs

Every case the original head-to-head scored (the 98 files in
`results/ruggieri_head_to_head/sigma_h`: Lung-DIR-QA, POPI, abdomen and liver). This
rule ignores every value. For each case, our side rebuilds the inputs exactly as the
original run did: the unchanged case preparation, the saved forward mean field from
lung run 49253592803 or abdomen and liver run 49440826587, the fixed and moving
images on our 2 mm grid, the field as [dz, dy, dx] mm. Both implementations get the
same arrays; theirs gets them as float32, as their own pipeline does. Each side makes
its own body masks with its own code. No registration is run.

## Measurements

Per case:

* whether the fixed and the moving body masks are identical;
* the largest and the 99th percentile absolute difference between the two sigma_h
  maps inside our fixed body (sigma_h is unitless, in [0, 1]);
* at every scored landmark of every reading, both maps sampled with our sampler: the
  largest absolute difference, and the Spearman correlation between the two;
* that our rerun reproduces the original run's stored landmark values (reported).

* that our rebuild today reproduces the landmark values the original head-to-head
  stored and used (largest gap), because a match with a drifted rebuild would verify
  something the head-to-head never used;
* their own landmark sampler (`predict_landmark_sigma`) on their map, against ours on
  their map (largest gap), so their error bar at the landmarks is their code end to end;
* their own convention check, `check_warp` in `conventions_check.py`, on the same
  arrays: the warped moving image must leave at most 0.7 of the unwarped residual in
  the body. Identical inputs cannot catch a convention error both sides share (axis or
  channel order, sign, field direction); this can. Its known-bad control, the field
  channels reversed, is run too and should fail.

A case where their code raises an error is reported with the error; a crash on our
inputs is itself a compatibility finding.

Diagnostics, no verdict: their map on our body masks (mask versus map difference);
their map with the R clip at 0.99 (see "What the code cannot settle"). A likely
source of small differences, for information: their warp uses `grid_sample` with zero
padding and corner alignment, which blends with zero up to one voxel outside the
volume, while ours uses SciPy's constant mode.

Calibration, once, on the arrays the original comparison used (every cohort,
reading and regime with at least five cases, all four arms): whether the fold
partitions are identical, the largest gap between the scalars fitted per fold by
their `fit_c_grid` and ours, the gap in pooled out-of-fold LECE between their
`compute_lece` and ours, and, by calling their `kfold_calibrate` itself, the gaps in
its per-fold scalars and per-fold test LECE (its mean is what their tables report).

## Outcomes, fixed now

Per case:

* **matches:** both masks identical, largest map difference in the body at most
  0.001, largest landmark difference at most 0.001, and our rebuild within 0.001 of
  the stored head-to-head values;
* **small differences:** not a match, but every landmark difference at most 0.01, our
  rebuild within 0.01 of the stored values, and every Spearman between the two maps'
  landmark values at least 0.99 (readings where either is constant have no Spearman).
  This grade looks at the landmark values, which the head-to-head used; the map
  difference is reported beside it;
* **material:** anything else;
* **their error:** their code raised an error; the case counts as unchecked.

Overall:

* **not established:** any Lung-DIR-QA case (the primary cohort) has no check, or fewer
  than 90% of the cases of POPI, abdomen or liver have one (their code fails, or a job
  ends with no record after one unchanged rerun of failed jobs); or their `check_warp`
  passes on fewer than 90% of the Lung-DIR-QA cases. Said in those words, with the
  unchecked cases named and their errors quoted. Abdomen and liver cases can fail
  `check_warp` for honest reasons (registrations that got worse) and are reported
  without a rule.
* **materially different:** any case is material.
* **small differences:** otherwise, if any case has small differences, or the
  calibration check finds a fold, scalar (above 1e-6) or LECE (above 1e-6 mm) gap.
* **matches:** every case matches and the calibration check matches.

## What happens under each outcome

* **Matches:** the paper and site may say, with N the number of cases checked and any
  unchecked cases named: "On N of our 98 cases, our reimplementation gave the same
  sigma_h as their released code (v1.0.0) on the same inputs, within 0.001. This does
  not reproduce their published results, which used their own registrations and
  grids." Nothing is rerun. The head-to-head result stands as it is.
* **Small differences or materially different:** the original head-to-head is rerun
  with their landmark values in place of ours, using the unchanged frozen compare
  code and rules (`scripts/ruggieri_head_to_head.py compare`), for every cohort. Both
  versions are reported side by side. The earlier results are kept, not replaced. If a
  verdict or rank in the head-to-head changes, the paper and every public claim that
  cites it are corrected, through the paper thread and the presence thread, and the
  change is described as caused by a difference between our reimplementation and
  their code.
* **Not established:** reported as such; the head-to-head stays labelled as using a
  reimplementation that was not checked against their code.

## What the code cannot settle

The paper is behind a paywall and was not read in full. We cannot confirm from the
code alone that `sigma_body_local` with these defaults is exactly what produced every
number in the published paper. Their README maps Algorithm 1 to `sigma_body_local`, and
`q22_recompute_sigma_BL.py` calls it with its defaults (no clip of R). But that script's
docstring says "clip R/J = 0.99/0.95", it writes `ratio_clip_percentile: 0.99` into its
output metadata from a dictionary it never passes, the function's comment says
`clip_r=0.99` reproduces an earlier version, and the module docstring calls
`sigma_body_local` a "candidate, not yet approved". So whether the published tables
used the R clip is open; the clip diagnostic above shows how much it would change the
map. Their own
registrations, native-resolution grids and landmarks are not used here, so this
check says nothing about reproducing their published LECE values.

## Running

`.github/workflows/ruggieri-code-check.yml`, started by hand from `main` after this
protocol is merged. One job per case writes the inputs with our code, runs their
code in a separate environment, and compares. The last job runs the calibration
check and the summary, and commits `results/ruggieri_code_check/` to a new branch
`ruggieri-code-check-results-<run>-<attempt>`. The first run whose summary job
completes is the result; a later run is not used to replace it. On pull
requests, one job runs both implementations on a made-up phantom to check the code
path (shape and finite values only, no case data).
