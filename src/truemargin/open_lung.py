"""Open lung-CT landmark validation: readers, geometry and landmark outcomes.

This module serves the prospectively frozen protocol in
``docs/open_lung_landmark_protocol.md``. It reads two openly downloadable lung CT
landmark datasets, puts each image pair on one analysis grid, and turns a frozen
ensemble result into per-landmark error and signal values.

Coordinate frames used here:

* *source physical frame*: millimetres in each dataset's own image frame;
* *grid frame*: millimetres from the analysis-grid origin with identity direction,
  which is the frame of every displacement field returned by
  ``truemargin.registration.baseline_bspline_registration`` (it builds images with
  ``GetImageFromArray`` and therefore a zero origin).

The fixed image defines the analysis grid. The moving image is resampled onto the
same grid after a landmark-free pre-alignment (identity for POPI 4DCT phases, which
share one scanner frame; geometric-centre translation for Lung-DIR-QA, whose two
scans have unrelated frames). A displacement ``u`` at grid point ``q`` maps the
fixed landmark to grid point ``q + u(q)``, which is converted back to the moving
image's source frame through the same pre-alignment.

No function here chooses a setting from landmark outcomes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import numpy as np

from truemargin import comparators

ANALYSIS_SPACING_MM = 2.0
POPI_CASES = ("bl", "ng", "dx", "gt", "mm2", "bh")
POPI_FIXED_PHASE = "50"
POPI_MOVING_PHASE = "00"
LDQ_CASES = tuple(f"case{index}" for index in range(1, 31))


@dataclass(frozen=True)
class Geometry:
    """Image geometry in SimpleITK (x, y, z) order."""

    size_xyz: tuple[int, int, int]
    spacing_xyz: tuple[float, float, float]
    origin_xyz: tuple[float, float, float]
    direction: tuple[float, ...]

    def __post_init__(self) -> None:
        if len(self.size_xyz) != 3 or any(int(v) <= 0 for v in self.size_xyz):
            raise ValueError("size_xyz must contain three positive integers")
        spacing = np.asarray(self.spacing_xyz, dtype=np.float64)
        if spacing.shape != (3,) or not np.isfinite(spacing).all() or np.any(spacing <= 0):
            raise ValueError("spacing_xyz must contain three finite positive values")
        origin = np.asarray(self.origin_xyz, dtype=np.float64)
        if origin.shape != (3,) or not np.isfinite(origin).all():
            raise ValueError("origin_xyz must contain three finite values")
        direction = np.asarray(self.direction, dtype=np.float64)
        if direction.shape != (9,) or not np.isfinite(direction).all():
            raise ValueError("direction must contain nine finite values")
        matrix = direction.reshape(3, 3)
        if not np.allclose(matrix.T @ matrix, np.eye(3), rtol=0.0, atol=1e-6):
            raise ValueError("direction must be orthonormal")

    @property
    def matrix(self) -> np.ndarray:
        return np.asarray(self.direction, dtype=np.float64).reshape(3, 3)

    def index_to_physical(self, index_xyz: np.ndarray) -> np.ndarray:
        """Map continuous zero-based (i, j, k) indices to source physical mm."""
        index = _points(index_xyz)
        scaled = index * np.asarray(self.spacing_xyz, dtype=np.float64)
        return scaled @ self.matrix.T + np.asarray(self.origin_xyz, dtype=np.float64)

    def physical_to_index(self, points_xyz: np.ndarray) -> np.ndarray:
        """Inverse of :meth:`index_to_physical`."""
        points = _points(points_xyz)
        local = (points - np.asarray(self.origin_xyz, dtype=np.float64)) @ self.matrix
        return local / np.asarray(self.spacing_xyz, dtype=np.float64)

    def centre_physical(self) -> np.ndarray:
        """Physical position of the geometric centre of the voxel-centre lattice."""
        centre = (np.asarray(self.size_xyz, dtype=np.float64) - 1.0) / 2.0
        return self.index_to_physical(centre[None, :])[0]


def _points(values: Any) -> np.ndarray:
    points = np.asarray(values, dtype=np.float64)
    if points.ndim != 2 or points.shape[1] != 3 or not np.isfinite(points).all():
        raise ValueError("points must be a finite (n, 3) array")
    return points


def _numeric_rows(text: str) -> np.ndarray:
    rows: list[list[float]] = []
    for line_number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.replace(",", " ").replace("\t", " ").split()
        try:
            values = [float(field) for field in fields]
        except ValueError as exc:
            raise ValueError(f"line {line_number}: non-numeric landmark row") from exc
        rows.append(values)
    if not rows:
        raise ValueError("no landmark rows found")
    widths = {len(row) for row in rows}
    if len(widths) != 1:
        raise ValueError(f"inconsistent landmark row widths: {sorted(widths)}")
    array = np.asarray(rows, dtype=np.float64)
    if not np.isfinite(array).all():
        raise ValueError("landmark rows must be finite")
    return array


def read_popi_points(text: str) -> np.ndarray:
    """Read a POPI ``.pts`` file as source-physical x/y/z millimetres.

    The dataset page states that landmarks are defined in the MHD coordinate
    system. Each data row is read as three numbers; a row of any other width is
    rejected rather than guessed.
    """
    array = _numeric_rows(text)
    if array.shape[1] != 3:
        raise ValueError(f"POPI rows must have 3 values, found {array.shape[1]}")
    return array


def ldq_txt_to_index(rows: np.ndarray) -> np.ndarray:
    """Convert Lung-DIR-QA ``nii-txt`` landmark rows to zero-based NIfTI indices.

    The dataset's ``.mat`` representation stores MATLAB (one-based) indices of
    arrays that equal the NIfTI voxel arrays with the first two axes swapped and
    both reversed; this relation was checked on the voxel data of case 3
    (``docs/open_lung_landmark_protocol.md``). Its ``nii-txt`` rows equal
    ``(I - c, J - r, s)`` for a ``.mat`` row ``(r, c, s)`` and NIfTI sizes
    ``(I, J)``. Translating the one-based ``.mat`` position into zero-based NIfTI
    indices therefore gives ``(i, j, k) = (txt_x, txt_y, txt_z - 1)``.
    """
    array = _points(rows)
    return array - np.array([0.0, 0.0, 1.0])


def ldq_txt_to_index_sensitivity(rows: np.ndarray) -> np.ndarray:
    """Pre-registered sensitivity reading: every ``nii-txt`` column zero-based."""
    return _points(rows).copy()


def analysis_geometry(fixed: Geometry, spacing_mm: float = ANALYSIS_SPACING_MM) -> Geometry:
    """Isotropic grid covering the fixed image extent, identity direction.

    The origin is the fixed image's first voxel centre expressed in the fixed
    image's own (direction-applied) frame; the grid uses identity direction, so a
    fixed image with a non-identity direction is rejected here instead of being
    silently reoriented.
    """
    if not math.isfinite(spacing_mm) or spacing_mm <= 0:
        raise ValueError("spacing_mm must be finite and positive")
    if not np.allclose(fixed.matrix, np.eye(3), rtol=0.0, atol=1e-6):
        raise ValueError("fixed image direction must be identity for this protocol")
    extent = (np.asarray(fixed.size_xyz, dtype=np.float64) - 1.0) * np.asarray(
        fixed.spacing_xyz, dtype=np.float64
    )
    size = tuple(int(math.floor(value / spacing_mm)) + 1 for value in extent)
    return Geometry(
        size_xyz=(size[0], size[1], size[2]),
        spacing_xyz=(spacing_mm, spacing_mm, spacing_mm),
        origin_xyz=tuple(float(v) for v in fixed.origin_xyz),  # type: ignore[arg-type]
        direction=(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
    )


def centre_translation(fixed: Geometry, moving: Geometry) -> np.ndarray:
    """Translation t with ``moving_point = fixed_frame_point + t`` aligning centres."""
    return moving.centre_physical() - fixed.centre_physical()


@dataclass(frozen=True)
class PreparedPair:
    case_id: str
    fixed_zyx: np.ndarray
    moving_zyx: np.ndarray
    grid: Geometry
    translation_xyz: np.ndarray
    fixed_points_grid: np.ndarray
    moving_points_source: np.ndarray
    inside: np.ndarray


def resample_to_grid(image: Any, grid: Geometry, translation_xyz: np.ndarray, fill: float):
    """Resample a SimpleITK image onto ``grid`` through ``x -> x + translation``."""
    import SimpleITK as sitk

    transform = sitk.TranslationTransform(3, tuple(float(v) for v in translation_xyz))
    return sitk.Resample(
        image,
        list(grid.size_xyz),
        transform,
        sitk.sitkLinear,
        list(grid.origin_xyz),
        list(grid.spacing_xyz),
        list(grid.direction),
        float(fill),
        sitk.sitkFloat32,
    )


def landmarks_inside(points_grid: np.ndarray, grid: Geometry) -> np.ndarray:
    """Whether grid-frame points lie inside the voxel-centre lattice."""
    points = _points(points_grid)
    index = points / np.asarray(grid.spacing_xyz, dtype=np.float64)
    upper = np.asarray(grid.size_xyz, dtype=np.float64) - 1.0
    return np.all(index >= 0.0, axis=1) & np.all(index <= upper, axis=1)


def source_to_grid(points_source: np.ndarray, grid: Geometry) -> np.ndarray:
    """Fixed-image source frame to grid frame (identity direction)."""
    return _points(points_source) - np.asarray(grid.origin_xyz, dtype=np.float64)


def grid_to_moving_source(
    points_grid: np.ndarray, grid: Geometry, translation_xyz: np.ndarray
) -> np.ndarray:
    """Grid frame to the moving image's source frame through the pre-alignment."""
    return (
        _points(points_grid)
        + np.asarray(grid.origin_xyz, dtype=np.float64)
        + np.asarray(translation_xyz, dtype=np.float64)
    )


def landmark_outcomes(
    *,
    u_mean: np.ndarray,
    sigma: np.ndarray,
    fixed_points_grid: np.ndarray,
    moving_points_source: np.ndarray,
    grid: Geometry,
    translation_xyz: np.ndarray,
) -> dict[str, np.ndarray]:
    """Per-landmark error, pre-registration error, spread and displacement size.

    Every point must already be inside the grid; the caller records and removes
    outside points before this call so that exclusions are explicit.
    """
    spacing = grid.spacing_xyz
    fixed_points = _points(fixed_points_grid)
    moving_points = _points(moving_points_source)
    if fixed_points.shape != moving_points.shape:
        raise ValueError("fixed and moving landmark arrays must match")
    sigma_values = comparators.sample_scalar_physical(sigma, fixed_points, spacing)
    displacement = comparators.sample_vector_physical(u_mean, fixed_points, spacing)
    predicted_grid = fixed_points + displacement
    predicted_source = grid_to_moving_source(predicted_grid, grid, translation_xyz)
    initial_source = grid_to_moving_source(fixed_points, grid, translation_xyz)
    return {
        "error_mm": np.linalg.norm(predicted_source - moving_points, axis=1),
        "initial_error_mm": np.linalg.norm(initial_source - moving_points, axis=1),
        "spread_mm": sigma_values,
        "displacement_mm": np.linalg.norm(displacement, axis=1),
    }


# ---------------------------------------------------------------------------
# Pre-registered analysis
# ---------------------------------------------------------------------------

PRIMARY_SIGNAL = "spread"
COMPARATORS = ("ice", "residual", "jacobian", "displacement")
BOOTSTRAP_REPLICATES = 10_000
BOOTSTRAP_SEED = 20261213


def normalized_aurc(error: np.ndarray, score: np.ndarray) -> float:
    """Normalized area under the risk-coverage curve (0 oracle, 1 random).

    Locations are kept in increasing score order; tied scores share their block
    mean, matching ``scripts/ranking_metrics.py``.
    """
    error_values = np.asarray(error, dtype=np.float64)
    score_values = np.asarray(score, dtype=np.float64)
    if (
        error_values.ndim != 1
        or error_values.shape != score_values.shape
        or len(error_values) < 2
        or not np.isfinite(error_values).all()
        or not np.isfinite(score_values).all()
    ):
        raise ValueError("error and score must be matching finite vectors of length >= 2")

    def aurc(values: np.ndarray, keys: np.ndarray) -> float:
        order = np.argsort(keys, kind="mergesort")
        sorted_keys = keys[order]
        sorted_values = values[order].copy()
        start = 0
        while start < len(sorted_keys):
            stop = start + 1
            while stop < len(sorted_keys) and sorted_keys[stop] == sorted_keys[start]:
                stop += 1
            sorted_values[start:stop] = sorted_values[start:stop].mean()
            start = stop
        curve = np.cumsum(sorted_values) / np.arange(1, len(sorted_values) + 1)
        return float(curve.mean())

    oracle = aurc(error_values, error_values)
    random = float(error_values.mean())
    if random - oracle <= 0:
        return float("nan")
    return (aurc(error_values, score_values) - oracle) / (random - oracle)


def case_metrics(error: np.ndarray, score: np.ndarray) -> dict[str, Any]:
    """Within-case Spearman, normalized AURC and the frozen blind-spot rule."""
    from scipy.stats import spearmanr

    error_values = np.asarray(error, dtype=np.float64)
    score_values = np.asarray(score, dtype=np.float64)
    if error_values.shape != score_values.shape or error_values.ndim != 1:
        raise ValueError("error and score must be matching vectors")
    if len(error_values) < 4:
        raise ValueError("at least four landmarks are required")
    if not np.isfinite(error_values).all() or not np.isfinite(score_values).all():
        raise ValueError("error and score must be finite")
    degenerate = bool(np.ptp(score_values) == 0 or np.ptp(error_values) == 0)
    rho = None if degenerate else float(spearmanr(score_values, error_values).statistic)
    high_error = error_values >= np.quantile(error_values, 0.75)
    low_score = score_values <= np.quantile(score_values, 0.25)
    return {
        "status": "undefined" if rho is None else "complete",
        "rho": rho,
        "normalized_aurc": None if degenerate else normalized_aurc(error_values, score_values),
        "blind_spots": int(np.sum(high_error & low_score)),
        "landmarks": int(len(error_values)),
    }


def bootstrap_median_interval(
    values: np.ndarray,
    *,
    seed: int = BOOTSTRAP_SEED,
    replicates: int = BOOTSTRAP_REPLICATES,
) -> list[float]:
    """Percentile 95% interval of the median over cases resampled with replacement."""
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1 or array.size == 0 or not np.isfinite(array).all():
        raise ValueError("bootstrap input must be a finite non-empty vector")
    rng = np.random.default_rng(seed)
    medians = np.median(rng.choice(array, size=(replicates, array.size), replace=True), axis=1)
    low, high = np.quantile(medians, [0.025, 0.975])
    return [float(low), float(high)]


def cohort_summary(cases: dict[str, dict[str, Any]], expected_ids: tuple[str, ...]) -> dict:
    """Aggregate case-level records for one cohort under the frozen rules.

    ``cases[case_id]`` holds ``{"status": ..., "signals": {name: case_metrics}}``.
    A case whose forward ensemble failed has ``status == "target_incomplete"`` and
    counts against the primary analysis rather than being dropped.
    """
    from scipy.stats import binomtest

    if set(cases) != set(expected_ids) or len(expected_ids) != len(set(expected_ids)):
        raise ValueError("cohort records must cover exactly the frozen case identities")
    complete = [
        case_id
        for case_id in expected_ids
        if cases[case_id].get("status") == "complete"
        and cases[case_id]["signals"][PRIMARY_SIGNAL]["rho"] is not None
    ]
    incomplete = [case_id for case_id in expected_ids if case_id not in complete]
    summary: dict[str, Any] = {
        "expected_cases": len(expected_ids),
        "assessable_cases": len(complete),
        "not_assessable_case_ids": incomplete,
        "bootstrap": {"replicates": BOOTSTRAP_REPLICATES, "seed": BOOTSTRAP_SEED},
    }
    if not complete:
        summary["status"] = "primary_not_assessable"
        return summary

    target = np.asarray(
        [cases[c]["signals"][PRIMARY_SIGNAL]["rho"] for c in complete], dtype=np.float64
    )
    positive = int(np.sum(target > 0))
    summary.update(
        {
            "status": "complete" if not incomplete else "complete_with_exclusions",
            "spread_median_rho": float(np.median(target)),
            "spread_median_rho_95": bootstrap_median_interval(target),
            "spread_positive_cases": positive,
            "spread_sign_test_one_sided_p": float(
                binomtest(positive, len(target), 0.5, alternative="greater").pvalue
            ),
            "spread_median_normalized_aurc": _median_or_none(
                [cases[c]["signals"][PRIMARY_SIGNAL]["normalized_aurc"] for c in complete]
            ),
            "spread_blind_spots": int(
                sum(cases[c]["signals"][PRIMARY_SIGNAL]["blind_spots"] for c in complete)
            ),
            "spread_cases_with_blind_spots": int(
                sum(cases[c]["signals"][PRIMARY_SIGNAL]["blind_spots"] > 0 for c in complete)
            ),
            "landmarks": int(
                sum(cases[c]["signals"][PRIMARY_SIGNAL]["landmarks"] for c in complete)
            ),
        }
    )
    comparisons: dict[str, Any] = {}
    for name in COMPARATORS:
        valid = [c for c in complete if cases[c]["signals"].get(name, {}).get("rho") is not None]
        rhos = [cases[c]["signals"][name]["rho"] for c in valid]
        differences = [
            cases[c]["signals"][PRIMARY_SIGNAL]["rho"] - cases[c]["signals"][name]["rho"]
            for c in valid
        ]
        comparisons[name] = {
            "assessable_cases": len(valid),
            "not_assessable_case_ids": [c for c in complete if c not in valid],
            "median_rho": float(np.median(rhos)) if rhos else None,
            "positive_cases": int(sum(r > 0 for r in rhos)),
            "median_normalized_aurc": _median_or_none(
                [cases[c]["signals"][name]["normalized_aurc"] for c in valid]
            ),
            "blind_spots": int(sum(cases[c]["signals"][name]["blind_spots"] for c in valid)),
            "spread_minus_comparator_median": (
                float(np.median(differences)) if differences else None
            ),
            "spread_minus_comparator_95": (
                bootstrap_median_interval(np.asarray(differences)) if differences else None
            ),
            "spread_better_cases": int(sum(d > 0 for d in differences)),
        }
        interval = comparisons[name]["spread_minus_comparator_95"]
        comparisons[name]["verdict"] = (
            "not_assessable"
            if interval is None
            else (
                "spread_better"
                if interval[0] > 0
                else "comparator_better" if interval[1] < 0 else "no_established_difference"
            )
        )
    summary["comparators"] = comparisons
    return summary


def _median_or_none(values: list[Any]) -> float | None:
    finite = [float(v) for v in values if v is not None and math.isfinite(float(v))]
    return float(np.median(finite)) if finite else None
