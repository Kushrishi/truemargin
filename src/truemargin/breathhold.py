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


def sample_field_scalar(volume: np.ndarray, points_mm_xyz: np.ndarray) -> np.ndarray:
    """Trilinear sample of a scalar (z, y, x) grid at points (x, y, z mm)."""
    idx = points_mm_xyz / GRID_MM
    coords = np.stack([idx[:, 2], idx[:, 1], idx[:, 0]])
    return ndimage.map_coordinates(volume, coords, order=1, mode="nearest")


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
    offset_xyz: np.ndarray | None = None,
) -> np.ndarray:
    """One registration with a candidate setting; field (3, z, y, x), x first, in mm.

    ``offset_xyz`` moves the moving image's origin by ``+d`` as in the offset
    ensemble (``elastix_backbone``); the returned field is in the unshifted frame.
    """
    d = np.zeros(3) if offset_xyz is None else np.asarray(offset_xyz, dtype=np.float64)
    import itk

    if setting.mask and fixed_mask_zyx is None:
        raise ValueError(f"{setting.name} needs a fixed lung mask")
    spacing = (GRID_MM,) * 3
    fixed = elastix_backbone._itk_image(fixed_zyx, spacing, (0.0, 0.0, 0.0))
    moving = elastix_backbone._itk_image(moving_zyx, spacing, tuple(float(v) for v in d))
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
    return np.ascontiguousarray(np.moveaxis(field - d, -1, 0))


# ---------------- Part 2: ensemble, round-trip and Contrastive Discrepancy ----------------

CD_SCALE = 1.05  # the CD paper's default group action (isotropic scaling about the centre)


def ensemble(
    fixed_zyx: np.ndarray,
    moving_zyx: np.ndarray,
    setting: Setting,
    files: dict[str, Path],
    *,
    fixed_mask_zyx: np.ndarray | None = None,
) -> dict:
    """Nine-member offset ensemble (``elastix_backbone.OFFSETS_MM``, seeds BASE + k)."""
    from truemargin import ensemble as ens

    shape = (3, *fixed_zyx.shape)
    diagonal = float(np.linalg.norm(np.array(fixed_zyx.shape) * GRID_MM))
    fields, reasons, seconds = [], [], []
    for k in range(elastix_backbone.MEMBERS):
        t0 = time.time()
        try:
            f = register(
                fixed_zyx,
                moving_zyx,
                setting,
                files,
                fixed_mask_zyx=fixed_mask_zyx,
                seed=SEED + k,
                offset_xyz=elastix_backbone.OFFSETS_MM[k],
            )
            reason = ens.validate_member_field(f, expected_shape=shape, crop_diagonal_mm=diagonal)
        except Exception as exc:
            f, reason = None, f"registration_exception:{type(exc).__name__}:{exc}"[:300]
        seconds.append(round(time.time() - t0, 1))
        reasons.append(reason or "ok")
        if reason is None and f is not None:
            fields.append(f)
    complete = len(fields) == elastix_backbone.MEMBERS
    u_mean, sigma = ens.summarize_fields(fields) if complete else (None, None)
    return dict(complete=complete, u_mean=u_mean, sigma=sigma, reasons=reasons, seconds=seconds)


def warp(image_zyx: np.ndarray, field: np.ndarray) -> np.ndarray:
    """Moving image resampled into the fixed frame: M(x + u(x)), linear."""
    zz, yy, xx = np.meshgrid(
        *[np.arange(n, dtype=np.float64) for n in image_zyx.shape], indexing="ij"
    )
    coords = np.stack([zz + field[2] / GRID_MM, yy + field[1] / GRID_MM, xx + field[0] / GRID_MM])
    return ndimage.map_coordinates(image_zyx, coords, order=1, mode="nearest").astype(np.float32)


def scale_about_centre(image_zyx: np.ndarray, factor: float = CD_SCALE) -> np.ndarray:
    """g M with g = isotropic scaling about the image centre: (g M)(x) = M(c + (x - c) / s)."""
    c = (np.array(image_zyx.shape, dtype=np.float64) - 1.0) / 2.0
    matrix = np.eye(3) / factor
    return ndimage.affine_transform(
        image_zyx, matrix, offset=c - matrix @ c, order=1, mode="nearest"
    ).astype(np.float32)


def contrastive_discrepancy(
    fixed_zyx: np.ndarray,
    moving_zyx: np.ndarray,
    setting: Setting,
    files: dict[str, Path],
    mask_zyx: np.ndarray,
) -> dict:
    """CD2 and CD3 (Li, Li et al., MedIA 2026) on our backbone, one seed, no offset."""
    fm = mask_zyx if setting.mask else None
    gm = scale_about_centre(moving_zyx)
    wa = warp(moving_zyx, register(fixed_zyx, moving_zyx, setting, files, fixed_mask_zyx=fm))
    wb = warp(gm, register(fixed_zyx, gm, setting, files, fixed_mask_zyx=fm))
    m = mask_zyx > 0
    residual = register(wa, wb, setting, files, fixed_mask_zyx=fm)
    return dict(
        cd2=float(np.abs(wa - wb)[m].mean()),
        cd3_mm=float(np.linalg.norm(residual, axis=0)[m].mean()),
    )


def ice_field(forward: np.ndarray, reverse: np.ndarray, points_mm: np.ndarray) -> np.ndarray:
    """Round-trip error |x + u_f(x) + u_r(x + u_f(x)) - x| at points (NaN off-grid)."""
    mapped = points_mm + sample_field(forward, points_mm)
    upper = (np.array(forward.shape[1:][::-1]) - 1) * GRID_MM
    ok = np.all((mapped >= 0) & (mapped <= upper), axis=1)
    out = np.full(len(points_mm), np.nan)
    out[ok] = np.linalg.norm(mapped[ok] + sample_field(reverse, mapped[ok]) - points_mm[ok], axis=1)
    return out


def mask_points_mm(mask_zyx: np.ndarray, stride: int = 2) -> np.ndarray:
    """Grid points (x, y, z mm) inside the mask, every ``stride`` voxels per axis."""
    z, y, x = np.nonzero(mask_zyx[::stride, ::stride, ::stride])
    return np.stack([x, y, z], axis=1).astype(np.float64) * stride * GRID_MM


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
