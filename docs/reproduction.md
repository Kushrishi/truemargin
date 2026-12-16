# Reproduction

The controlled studies are complete. [Current status](../research/STATE.md) links
the result reports. Historical execution instructions below describe the original
runs, not new experiments.

## Environment

Use Python 3.12 and a Git checkout. Tests that verify source provenance need the
checkout's Git metadata; a downloaded source archive is not equivalent.

Install the OpenSlide system library before the Python dependencies. CI tests
Ubuntu and macOS:

```bash
# Ubuntu
sudo apt-get update
sudo apt-get install -y libopenslide0

# macOS, using Homebrew
brew install openslide
```

Run only the command for your operating system. From the repository root, create
an isolated Python environment and install both dependency groups:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[realdata,dev]"
```

The `realdata` group supplies SimpleITK and the Python OpenSlide interface; the
`dev` group supplies the test and code-checking tools. Installing `dev` alone is
not sufficient for the full test suite.

Three optional groups cover the other backbones and the trained error model:
`elastix` (itk-elastix), `unigradicon` (the uniGradICON network and PyTorch) and
`predictor` (scikit-learn); `all` installs every group except `dev`. CI installs
`predictor` so the error-model tests run. The study workflows pin exact versions
of these packages.

## Software verification

Run:

```bash
ruff check src tests scripts
black --check src tests scripts
mypy
pytest
```

These checks do not require the TCIA imaging dataset. Alongside synthetic
fixtures, the suite checks retained records and replays their specified numerical
calculations, including exploratory affine-scale fits and calibration-only
folds. It does not run a new imaging study or overwrite accepted results.

## Verify completed results without registration

From the repository root, using Python 3.12:

```bash
python scripts/verify_m6_phase_a_result.py results/m6_phase_a
python scripts/verify_m6_phase_b_result.py results/m6_phase_b
python scripts/ranking_metrics.py . --check
```

These standard-library verifiers check saved records, hashes, cohort identities
and numerical summaries. They do not download images, execute registration,
refit thresholds or access external landmarks. The first command checks the
30-anatomy calibration record; the second checks the separate 30-anatomy
evaluation record against the saved thresholds. The third recomputes the
post-hoc ranking metrics from those saved records and compares them with
`results/m6_exploratory/ranking_metrics.json`. A mismatch exits nonzero.

To redraw the descriptive figure from committed outputs:

```bash
python scripts/plot_m4_m6_evidence.py . /tmp/truemargin-evidence
```

This writes PNG and SVG files using the package's plotting dependencies. See the
[research guide](../research/README.md) and [results index](../results/README.md)
for the study names and saved files.

## Historical execution instructions

The remaining commands describe the original controlled-study execution. Use
its pinned source and protocol when reproducing it; editing a run request is not
an installation step. The external study has a separate design.

<a id="historical-m6-input-access-boundaries"></a>

## Historical input-access limits in the calibration study

The completed [input identity audit](../research/M6_INPUT_IDENTITY_AUDIT_COMPLETE.json)
hashed label payloads from all 80 official subjects, including the 20 reserved
leaderboard/test subjects. Its executed source,
`0542b1c724692c642a93e7369849b1942d37db53`, calls `archive.read()` in
`label_records()` for every partition. The recorded
[successful workflow run](https://github.com/Kushrishi/truemargin/actions/runs/36944145013)
therefore establishes label-byte access, not a metadata-only inspection. That
code hashes bytes without interpreting label voxels or computing registration
outcomes. The 20 reserved subjects were not used in the completed calibration-study
registration, calibration or evaluation; describing their labels as unopened
would still be inaccurate.

The calibration runner and workflow call `label_members()` on the full 60-subject
training-label archive before selecting a calibration subject. That helper
decompresses all label payloads, including those assigned to evaluation. The
separate staging helper verifies only calibration payloads, but that narrower
behavior does not describe the subsequent runner.

The retained `evaluation_accessed: false` fields therefore cannot establish
strict label-byte isolation. They describe the calibration execution record;
this source review does not establish that evaluation registration outcomes
were used for fitting. Original records and numerical results remain unchanged.

## Data

See [data/README.md](../data/README.md) for the TCIA collection, expected local
layout, HECaP ROI role and original anatomy split. Imaging data remain outside Git.

## Known-ground-truth execution

Before either execution mode starts, the runner verifies the frozen protocol
files against their public Git blob identities:

- base protocol: `98a747c502a4aca6d8e65f8373bc4e62a8f1b7a0`;
- Amendment 1: `1eafe77bb847b1a77229e267ef32e6bbedd27bc2`.

These blobs are byte-identical to the original private freeze commits recorded
in `research/DECISION_LOG.md`.

The first permitted scientific execution is geometry only:

```bash
python scripts/19_hyperparameter_known_gt_validation.py --geometry-only
```

This validates all 30 predeclared synthetic cases and exits before the
nine-member estimator is run.

Result-bearing execution is intentionally locked. After the geometry record is
reviewed and preserved, a separate research milestone must create
`research/KNOWN_GT_RUN_REQUEST.json` that pins the reviewed record and frozen
study contract. Only then may:

```bash
python scripts/19_hyperparameter_known_gt_validation.py --run-result-bearing
```

proceed.

Do not create the run request merely to bypass the gate.
