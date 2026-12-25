# Architecture

TrueMargin is organized around a validation problem rather than a product
workflow:

> **Does a registration-derived uncertainty or quality surrogate contain useful
> information about true local spatial registration error?**

The active architecture separates data/geometry, registration, surrogate
construction, validation, and provenance so a change at one layer cannot
silently redefine the scientific question.

## Coordinate convention

The current 3-D pipeline uses the following conventions:

- NumPy image grids: `(z, y, x)`;
- SimpleITK physical coordinates: `(x, y, z)` in millimetres;
- displacement-vector components: `(x, y, z)`;
- stored displacement fields: `(D, z, y, x)`;
- known synthetic transform: **fixed -> moving**.

The conversion between array index order and physical/vector order is explicit
and regression-tested.

For a fixed-domain location `x`, the known deformation is:

```text
u_true(x) = T_known(x) - x
```

and registration error is:

```text
error(x) = ||u_est(x) - u_true(x)||_2
```

## Completed controlled-study path

```mermaid
flowchart TD
    A["Real T2 anatomy and ROI"] --> B["Known synthetic deformation"]
    B --> C["Frozen registration ensemble"]
    B --> D["Known displacement and warped ROI"]
    C --> E["Spread and registration error at sampled points"]
    D --> E
    E --> F["Case summaries and anatomy-level analysis"]
```

The real-data zero-displacement analyses that motivated parts of the project are
historical development evidence. They are not the current pointwise
ground-truth validation path.

## External-study preparation

The deferred external study was prepared for real lung-image pairs. Image-only decoding, coordinate
conversion, per-member field publication and bounded field-cache calculations
are implemented. Runtime feasibility and independently recoverable fields remain
prerequisites; these modules do not constitute a completed external evaluation.
[Current status](../research/STATE.md) records where this work stopped; the
retired [roadmap](../research/ROADMAP.md) links to the last version of the conditional study plan.

## Module boundaries

| Layer | Main code | Responsibility |
| --- | --- | --- |
| I/O / geometry | `io_utils.py` | DICOM/mask loading, grid checks, coordinate sampling |
| registration | `registration.py` | B-spline registration and historical uncertainty mechanisms |
| candidate surrogate | `hyperparameter.py`, `ensemble.py` | fixed estimator definitions and member validation |
| error / calibration | `calibration.py` | displacement error, association/calibration primitives |
| external geometry | `dirlab.py`, `dirlab_reader.py`, `external_analysis.py` | image-only decoding, coordinate contracts and patient-level analysis |
| retained fields | `registration_member.py`, `field_checkpoint.py`, `member_retention.py` | completed fields, attempt records and verified copies |
| provenance | `provenance.py` | source/config/data fingerprints for checkpoints |
| experiment runners | `scripts/` | prospective experiment execution and reporting |

## Evidence hierarchy

The project deliberately distinguishes:

1. **mechanism viability**: can an estimator be computed reproducibly and is it
   non-inert?
2. **informativeness**: does a larger surrogate value rank larger known error?
3. **calibration**: does a numerical uncertainty scale have the stated
   coverage?
4. **blind spots**: where is error high despite a low surrogate value?
5. **robustness/generalization**: do conclusions survive deformation regimes,
   anatomies, datasets, and registration families?

Passing one layer does not imply the next.

## Current estimator

The active primary estimator is the prospectively promoted nine-member
registration-hyperparameter sensitivity ensemble:

```text
Mattes-MI bins:            32, 50, 64
LBFGSB gradient tolerance: 1e-4, 1e-5, 1e-6
mesh size:                 3
maximum iterations:        15
members:                   9
```

Its scalar `sigma` is an RMS spread of displacement fields across this
deterministic hyperparameter grid. It is a **sensitivity surrogate**, not a
Bayesian posterior standard deviation.

The completed known-deformation and calibration studies evaluate this surrogate.
See [current status](../research/STATE.md) for results and the external-study boundary.

## Provenance contract

Result checkpoints embed:

- exact result-defining source-file hashes;
- protocol/configuration parameters;
- data identity;
- project version;
- producing Git SHA.

Compatibility is based on the scientific source/configuration fingerprint, so a
documentation-only commit does not invalidate an otherwise identical expensive
checkpoint.

A checkpoint without valid provenance must not be silently reused.

## Data boundary

The project uses the public, de-identified TCIA
**Prostate Fused-MRI-Pathology** collection. Images, masks, and generated
checkpoints are excluded from ordinary Git history.

The HECaP cancer-extent masks are used as spatial ROIs. They do not provide a
measured T2-to-DCE displacement field. In the completed known-deformation study, exact
correspondence is instead created by a synthetic transform applied to a real T2
anatomy.

## Historical material

Historical experiment records remain in `research/`, `docs/` and Git history.
Dated protocols describe their own execution scope; [current status](../research/STATE.md)
identifies completed results and active work.

## Non-goals

TrueMargin is not currently:

- a medical device or clinical decision system;
- a claim of clinical registration accuracy;
- a new registration algorithm;
- a validated probabilistic posterior;
- an externally validated benchmark;
- a finished paper.

The project is an uncertainty/error validation study.
