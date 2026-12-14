# Open lung-CT landmark protocol: learned methods

**Status: frozen before any landmark error was computed with these methods.** This
file, `src/truemargin/unigradicon_backbone.py`,
`scripts/open_lung_unigradicon_case.py`, `scripts/open_lung_learned_predictor.py`,
the `--names` option of `scripts/open_lung_backbone_compare.py`, the
`--names`/`--extra-compare` options of `scripts/open_lung_report.py`, their tests
(`tests/test_open_lung_learned.py`) and the workflow
`.github/workflows/open-lung-learned-study.yml` are merged before the workflow is
run. Any later change to a frozen choice is a deviation and is reported next to the
result it affects.

## Why this study

The [baseline](open_lung_landmark_result.md) and [elastix](open_lung_elastix_result.md)
studies use classical, iterative registration and an untrained uncertainty signal
(ensemble spread). The closest published comparables are learned: a registration
network pretrained on many datasets, and a trained model that predicts
registration error from features such as ensemble spread. This study adds both, on
the same landmarks and with the same scoring code.

1. **Learned registration backbone.** Does the pretrained uniGradICON network,
   used as published, register these lungs as accurately as elastix, and does an
   offset ensemble around it give a spread that ranks its own error?
2. **Learned error predictor.** Does a regression forest trained on TrueMargin's
   per-landmark signals, in the style of Sokooti et al., rank held-out landmark
   error better than the spread alone or inverse consistency alone?

The baseline and elastix protocols, code, records and results are not changed.
This study writes to `results/open_lung_unigradicon/` and
`results/open_lung_learned/`.

## What was looked at before freezing

* The baseline and elastix results (35 and 34 cases). Their per-landmark records
  are inputs to part 2, so **part 2 on those two studies is not blind**: the
  ranking performance of each single signal is already known. Only the
  combination's performance is new. Part 2 on the uniGradICON records and all of
  part 1 are blind.
* uniGradICON on CPU, synthetic volumes only (no landmark read), measured with
  the PyPI torch 2.15.0 build because the CPU wheel index is not reachable from
  the development container: about 25 s and 5 GB per registration on a 250 × 250 × 229 grid without instance optimization;
  with the package's default 50-step instance optimization, more than 25 minutes
  and more than 13 GB on a 141 × 250 × 250 grid, stopped before it finished.
* `tests/test_open_lung_learned.py`: on a texture moved by (4, −2, 2) mm, the
  network's forward field recovers the shift and the reverse field its negative
  within 0.4 mm, for offsets of up to 2 mm per axis; with two scaling transforms
  standing in for the network, both field formulas match exactly.
* The intensity minimum of every case (in the baseline records): some
  Lung-DIR-QA images have no negative values (minimum 0 or 24).

## Part 1: uniGradICON offset ensemble

* **Model.** `unigradicon==1.0.6` (MIT licence) with its packaged weights
  (`Step_2_final.trch`, SHA-256
  `1fcfa02214540915cad7b768570add2b4247c22c516d75a21e0e8258f50254a6`, checked
  before use), `icon_registration==1.1.9`, CPU `torch==2.15.0`. Per the paper
  (Tian et al., MICCAI 2024; read through a summary of the arXiv v1 HTML), its
  lung training data is COPDGene; POPI, EMPIRE10 and Lung-DIR-QA are not named
  among its training or evaluation sets.
* **Call.** The package's CT preprocessing (clamp to −1000..1000 HU, rescale to
  0..1) and `icon_registration.itk_wrapper.register_pair` with
  `finetune_steps=None` (no instance optimization; the default does not fit the
  runners, see above). Nothing is tuned.
* **Intensities.** Images are put in Hounsfield units before preprocessing: an
  image with no negative values gets −1024 added (an unsigned store with rescale
  intercept −1024); any other image is used as is. The image residual comparator
  uses the unshifted intensities, as in the earlier studies.
* **Ensemble.** Nine members with the elastix study's offsets
  (`default_rng(20261214).uniform(-2, 2, (9, 3))` mm). The network reads voxel
  arrays and ignores the image origin, so the offset translates the moving
  content (`shifted(p) = moving(p − d)`, linear interpolation). One call gives
  both directions: forward `phi_AB(x) − x − d` on the fixed grid, reverse
  `phi_BA(y + d) − y` on the moving grid. Mean field, spread and member rule are
  the baseline's. Near the far edge of the grid, `y + d` can fall outside the
  network's field, where the transform adds no displacement; this affects the
  reverse field (and so ICE) only in the outermost voxel layer.
* **Grid, landmarks, scoring and analysis** are unchanged (`prepare_case`,
  `score_case`, `open_lung_analyze.py`).
* **Paired comparisons** (`open_lung_backbone_compare.py`, same rules as the
  elastix study): uniGradICON against the baseline and against elastix, for
  accuracy (case mean error) and ranking (each spread against its own error).

## Part 2: learned error predictor

* **Features** (per landmark, from each study's records, primary landmark
  reading only): spread, inverse consistency error, image residual, Jacobian
  deviation, displacement size. A landmark is used only if all five and its
  error are finite. A case whose record lacks a whole feature (for example ICE
  when its reverse ensemble was incomplete) is not used and is listed.
* **Target:** `log1p(error in mm)`.
* **Model:** scikit-learn 1.10.0 `RandomForestRegressor(n_estimators=300,
  min_samples_leaf=20, max_features=0.5, random_state=20261214)`.
* **Split:** train on odd-numbered Lung-DIR-QA cases; evaluate on even-numbered
  Lung-DIR-QA cases and on all POPI cases. A separate model is trained for each
  study (baseline, elastix, uniGradICON), on that study's own records.
* **Per evaluation case:** Spearman rho of the prediction, the spread and ICE
  against error on the same landmarks; mean absolute error in mm of the predicted
  error and of a constant prediction (the training median error).
* **Per cohort:** paired median differences, learned minus spread and learned
  minus ICE (rho), and learned minus constant (MAE), each with the frozen case
  bootstrap (10,000 replicates, seed 20261213). The verdict reads only the
  interval.

## What will be claimed, and what will not

* A verdict is claimed only when its interval excludes zero, per cohort. There
  is no minimum effect size, and the study makes many comparisons (3 studies ×
  2 cohorts × 3 for part 2, plus part 1) without a multiplicity correction, so
  each verdict is reported with its interval and read as descriptive. POPI has
  6 cases at most, so its intervals are wide and exclude zero only when all
  paired differences share a sign.
* Part 2 on the baseline and elastix records is reported as not blind.
* The learned predictor is TrueMargin's own model in the style of Sokooti et al.
  It is not their trained model, and no claim is made about how their model
  would do here.
* uniGradICON is run without instance optimization, so its accuracy here is not
  its best published setting. The comparison is with that setting only.
* The analysis grid is 2 mm for every method.

## Execution

Started by hand with `workflow_dispatch` on
`.github/workflows/open-lung-learned-study.yml` with `cases=all`, after this
protocol is merged. One job per case (180-minute limit); the aggregate job runs
both parts and pushes `open-lung-learned-results-<run id>-<attempt>`.

**One rerun rule.** A case job that fails for an infrastructure reason may be run
once more with the same commit and settings, using "re-run failed jobs" on the
same workflow run. A second failure is final, and the case is reported as not
assessable.
