"""Breath-hold lung settings: candidates, data layout and scoring.

Protocol: ``docs/breathhold_elastix_protocol.md`` (with Amendment 1). Part 1
picks one of eight elastix settings on Lung250M-4B training pairs by error
against the dataset's automatic CorrField correspondences. Nothing here reads a
manual landmark.

Lung250M-4B images are 1 mm isotropic. Pairs are ``case_NNN_1`` (fixed) and
``case_NNN_2`` (moving); CorrField rows are ``fixed i j k, moving i j k`` in
voxel indices of the image array (x first). Registration runs on a 2 mm grid made
by 2x2x2 block averaging, as in the other lung studies. A 2 mm voxel ``n``
covers 1 mm indices ``2n`` and ``2n + 1``, so a 1 mm index ``i`` sits at
``i - 0.5`` mm in the 2 mm grid frame (origin 0).
"""

from __future__ import annotations

import hashlib
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy import ndimage

from truemargin import elastix_backbone

ZOO = (
    "https://raw.githubusercontent.com/SuperElastix/ElastixModelZoo/"
    f"{elastix_backbone.ZOO_COMMIT}/models/"
)
PARAMETER_FILES = {
    "par0049": ("Par0049/Par0049_stdT-advanced.txt", elastix_backbone.PARAMETER_SHA256),
    "par0011_affine": (
        "Par0011/Parameters.Par0011.affine.txt",
        "d02b9127eb96c22d00b99782607206e2548187fb202807f6fff5582822d45d6a",
    ),
    "par0011_bspline1": (
        "Par0011/Parameters.Par0011.bspline1_s.txt",
        "6c0aae020db841e696f1e8944ce891e0efc7992624e0e8530c59fcf55a4d83a6",
    ),
    "par0011_bspline2": (
        "Par0011/Parameters.Par0011.bspline2_s.txt",
        "0fb821968ca514ad1125eb1aef7493a7d45b356cb2eb3483814962ef956e337d",
    ),
}
BSPLINE = {"par0049": ("par0049",), "par0011": ("par0011_bspline1", "par0011_bspline2")}
GRID_MM = 2.0
SEED = elastix_backbone.RANDOM_SEED_BASE
TIE_MM = 0.1
# itk-elastix 0.25.4 crashes (segmentation fault) when the bending-energy penalty
# in the Par0011 B-spline files runs on several threads; those stages run on one.
SINGLE_THREAD_STAGES = ("par0011_bspline1", "par0011_bspline2")
MAX_FAILED_SHARE = 0.10


@dataclass(frozen=True)
class Setting:
    name: str
    bspline: str
    affine: bool
    mask: bool

    @property
    def stages(self) -> tuple[str, ...]:
        return (("par0011_affine",) if self.affine else ()) + BSPLINE[self.bspline]

    @property
    def cost(self) -> tuple[int, int, str]:
        """Cheaper first: fewer stages, then no mask, then name (protocol tie rule)."""
        return (len(self.stages), int(self.mask), self.name)


SETTINGS = tuple(
    Setting(f"{b}{'+affine' if a else ''}{'+mask' if m else ''}", b, a, m)
    for b in ("par0049", "par0011")
    for a in (False, True)
    for m in (False, True)
)
BY_NAME = {s.name: s for s in SETTINGS}

# Development pairs (protocol Part 1): CC-BY training subsets only.
DEV_CASES = tuple(
    [f"{i:03d}" for i in range(57, 84)]  # L2R-LungCT
    + [f"{i:03d}" for i in range(84, 104) if i not in (94, 97)]  # TCIA-Ventilation
    + [f"{i:03d}" for i in range(12, 34)]  # TCIA-NLST
)
# Fresh test pairs (protocol Part 2); never read in Part 1.
TEST_CASES = ("054", "055", "056", "094", "097") + tuple(f"{i:03d}" for i in range(114, 124))
INHALE_EXHALE = ("054", "055", "056", "094", "097")


def subset(case: str) -> str:
    i = int(case)
    if 54 <= i <= 83:
        return "l2r-lungct"
    if 84 <= i <= 103:
        return "tcia-ventilation"
    if 12 <= i <= 33 or 114 <= i <= 123:
        return "tcia-nlst"
    raise ValueError(f"case {case} is not in a CC-BY subset used here")


def fetch_parameter_files(folder: Path, attempts: int = 4) -> dict[str, Path]:
    """Download the pinned parameter files and refuse any whose hash differs."""
    folder.mkdir(parents=True, exist_ok=True)
    out = {}
    for key, (rel, digest) in PARAMETER_FILES.items():
        path = folder / Path(rel).name
        if not path.exists():
            last: Exception | None = None
            for attempt in range(attempts):
                try:
                    with urllib.request.urlopen(ZOO + rel, timeout=120) as r:  # noqa: S310
                        path.write_bytes(r.read())
                    break
                except Exception as exc:  # pragma: no cover - network
                    last = exc
                    time.sleep(10 * (attempt + 1))
            else:  # pragma: no cover - network
                raise RuntimeError(f"parameter file download failed: {last}")
        got = hashlib.sha256(path.read_bytes()).hexdigest()
        if got != digest:
            raise RuntimeError(f"{rel}: hash {got} != {digest}")
        out[key] = path
    return out


def pool2(array_zyx: np.ndarray) -> np.ndarray:
    """2x2x2 block average (odd edges dropped)."""
    z, y, x = (n - n % 2 for n in array_zyx.shape)
    a = np.asarray(array_zyx[:z, :y, :x], dtype=np.float32)
    return a.reshape(z // 2, 2, y // 2, 2, x // 2, 2).mean(axis=(1, 3, 5))


def to_grid_mm(index_xyz: np.ndarray) -> np.ndarray:
    """1 mm voxel indices (x, y, z) to millimetres in the 2 mm grid frame."""
    return np.asarray(index_xyz, dtype=np.float64) - 0.5


def sample_field(field: np.ndarray, points_mm_xyz: np.ndarray) -> np.ndarray:
    """Trilinear displacement (n, 3) at points; field is (3, z, y, x) with x first."""
    idx = points_mm_xyz / GRID_MM
    coords = np.stack([idx[:, 2], idx[:, 1], idx[:, 0]])
    return np.stack(
        [ndimage.map_coordinates(field[c], coords, order=1, mode="nearest") for c in range(3)],
        axis=1,
    )


def point_errors(field: np.ndarray, fixed_mm: np.ndarray, moving_mm: np.ndarray) -> np.ndarray:
    return np.linalg.norm(fixed_mm + sample_field(field, fixed_mm) - moving_mm, axis=1)


def inside(points_mm: np.ndarray, shape_zyx: tuple[int, ...]) -> np.ndarray:
    hi = (np.array(shape_zyx[::-1]) - 1) * GRID_MM
    return np.all((points_mm >= 0) & (points_mm <= hi), axis=1)


def register(
    fixed_zyx: np.ndarray,
    moving_zyx: np.ndarray,
    setting: Setting,
    files: dict[str, Path],
    *,
    fixed_mask_zyx: np.ndarray | None = None,
    seed: int = SEED,
) -> np.ndarray:
    """One registration with a candidate setting; field (3, z, y, x), x first, in mm."""
    import itk

    if setting.mask and fixed_mask_zyx is None:
        raise ValueError(f"{setting.name} needs a fixed lung mask")
    spacing = (GRID_MM,) * 3
    fixed = elastix_backbone._itk_image(fixed_zyx, spacing, (0.0, 0.0, 0.0))
    moving = elastix_backbone._itk_image(moving_zyx, spacing, (0.0, 0.0, 0.0))
    params = itk.ParameterObject.New()
    for k, stage in enumerate(setting.stages):
        params.AddParameterFile(str(files[stage]))
        params.SetParameter(k, "RandomSeed", str(int(seed)))
        params.SetParameter(k, "WriteResultImage", "false")
    kwargs = {}
    if setting.mask and fixed_mask_zyx is not None:
        mask = itk.image_from_array(np.ascontiguousarray(fixed_mask_zyx > 0.5, dtype=np.uint8))
        mask.SetSpacing(spacing)
        kwargs["fixed_mask"] = mask
    _, transform = itk.elastix_registration_method(
        fixed,
        moving,
        parameter_object=params,
        log_to_console=False,
        number_of_threads=(
            1 if set(setting.stages) & set(SINGLE_THREAD_STAGES) else elastix_backbone.THREADS
        ),
        **kwargs,
    )
    with tempfile.TemporaryDirectory() as scratch:
        field = np.asarray(
            itk.transformix_deformation_field(moving, transform, output_directory=scratch),
            dtype=np.float64,
        )
    if field.shape != (*fixed_zyx.shape, 3):
        raise ValueError(f"field shape {field.shape} != {(*fixed_zyx.shape, 3)}")
    return np.ascontiguousarray(np.moveaxis(field, -1, 0))


def select(per_case: dict[str, dict[str, float | None]]) -> dict:
    """Protocol selection rule on per-case mean CorrField errors (None = failed)."""
    cases = sorted(per_case)
    failed = {s.name: sum(per_case[c].get(s.name) is None for c in cases) for s in SETTINGS}
    eligible = [s for s in SETTINGS if failed[s.name] <= MAX_FAILED_SHARE * len(cases)]
    complete = [c for c in cases if all(per_case[c].get(s.name) is not None for s in eligible)]
    medians = {s.name: float(np.median([per_case[c][s.name] for c in complete])) for s in eligible}
    best = min(medians.values())
    tied = sorted((s for s in eligible if medians[s.name] <= best + TIE_MM), key=lambda s: s.cost)
    return dict(
        chosen=tied[0].name,
        median_mean_error_mm=medians,
        tied_within_0_1_mm=[s.name for s in tied],
        failed_cases=failed,
        eligible=[s.name for s in eligible],
        cases_scored=len(complete),
        cases_total=len(cases),
    )
