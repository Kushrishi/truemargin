"""Write Lung250M-4B registrations as Learn2Reg displacement fields.

Learn2Reg scores a pair from one file, ``disp_<fixed>_<moving>.nii.gz``. Its
array has shape (X, Y, Z, 3) on the Learn2Reg fixed image's voxel grid, in voxel
units, and maps fixed voxel ``p`` to moving voxel ``p + disp[p]`` (see
``evaluation/utils.py`` in github.com/MDL-UzL/L2R). TrueMargin registers on a
2 mm grid in the Lung250M-4B frame, where a voxel index equals a position in mm.

Two index maps link the frames. Each is a 4 x 4 matrix taking a Learn2Reg voxel
index (x, y, z, 1) to a Lung250M-4B voxel index, one for the fixed scan and one
for the moving scan. ``estimate_index_map`` finds one from the two images alone,
so no landmark file is needed to build it.

The export is a resampling step only. It never reads landmarks, and the error it
reports on training pairs comes from points it is given.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy.ndimage import map_coordinates

from truemargin.open_lung import Geometry


@dataclass(frozen=True)
class RegisteredPair:
    """One TrueMargin direction: mean field on the analysis grid and its frame.

    ``direction`` is "forward" when the field was computed with Lung250M-4B
    scan ``_1`` as the fixed image, "reverse" when scan ``_2`` was fixed.
    """

    u_mean: np.ndarray  # (3, z, y, x), x first, mm
    grid: Geometry
    translation_xyz: np.ndarray
    direction: str

    def __post_init__(self) -> None:
        field = np.asarray(self.u_mean)
        expected = (3, *reversed(self.grid.size_xyz))
        if field.shape != expected:
            raise ValueError(f"field shape {field.shape} does not match grid {expected}")
        if not np.allclose(self.grid.matrix, np.eye(3)):
            raise ValueError("analysis grid must have identity direction")
        if self.direction not in ("forward", "reverse"):
            raise ValueError("direction must be 'forward' or 'reverse'")
        if not np.isfinite(field).all():
            raise ValueError("field has non-finite values")

    def map_points(self, points: np.ndarray) -> np.ndarray:
        """Lung250M-4B positions on this direction's fixed scan to its moving scan.

        Forward: scan ``_1`` to scan ``_2``. Reverse: scan ``_2`` to scan ``_1``.
        Outside the analysis grid the nearest edge displacement is used, so the
        output is defined everywhere Learn2Reg asks for it.
        """
        points = np.asarray(points, dtype=np.float64).reshape(-1, 3)
        origin = np.asarray(self.grid.origin_xyz, dtype=np.float64)
        shift = np.asarray(self.translation_xyz, dtype=np.float64)
        # The moving image was resampled onto the grid through x -> x + t, so
        # the reverse field lives on grid positions g = source - origin - t.
        start = origin if self.direction == "forward" else origin + shift
        end = origin + shift if self.direction == "forward" else origin
        grid_points = points - start
        index = grid_points / np.asarray(self.grid.spacing_xyz, dtype=np.float64)
        coords = index[:, ::-1].T  # z, y, x
        moved = np.stack(
            [
                map_coordinates(self.u_mean[c], coords, order=1, mode="nearest", prefilter=False)
                for c in range(3)
            ],
            axis=1,
        )
        return grid_points + moved + end


@dataclass(frozen=True)
class TargetPair:
    """Learn2Reg pair geometry: names, fixed grid size and the two index maps."""

    fixed_name: str
    moving_name: str
    fixed_size_xyz: tuple[int, int, int]
    fixed_to_lung250: np.ndarray  # 4 x 4, Learn2Reg fixed index -> Lung250M index
    moving_to_lung250: np.ndarray  # 4 x 4, Learn2Reg moving index -> Lung250M index
    lung250_fixed_scan: str  # "_1" or "_2": which Lung250M scan is the L2R fixed image

    def __post_init__(self) -> None:
        for name in ("fixed_to_lung250", "moving_to_lung250"):
            matrix = np.asarray(getattr(self, name), dtype=np.float64)
            if matrix.shape != (4, 4) or not np.allclose(matrix[3], (0, 0, 0, 1)):
                raise ValueError(f"{name} must be a 4 x 4 affine")
            if abs(np.linalg.det(matrix[:3, :3])) < 1e-6:
                raise ValueError(f"{name} is singular")
        if self.lung250_fixed_scan not in ("_1", "_2"):
            raise ValueError("lung250_fixed_scan must be '_1' or '_2'")
        if len(self.fixed_size_xyz) != 3 or min(self.fixed_size_xyz) < 1:
            raise ValueError("fixed_size_xyz needs three positive sizes")

    @property
    def file_name(self) -> str:
        return f"disp_{self.fixed_name}_{self.moving_name}.nii.gz"

    @property
    def needed_direction(self) -> str:
        return "forward" if self.lung250_fixed_scan == "_1" else "reverse"

    @classmethod
    def from_json(cls, data: dict[str, Any]) -> TargetPair:
        return cls(
            fixed_name=str(data["fixed_name"]),
            moving_name=str(data["moving_name"]),
            fixed_size_xyz=tuple(int(v) for v in data["fixed_size_xyz"]),  # type: ignore[arg-type]
            fixed_to_lung250=np.asarray(data["fixed_to_lung250"], dtype=np.float64),
            moving_to_lung250=np.asarray(data["moving_to_lung250"], dtype=np.float64),
            lung250_fixed_scan=str(data["lung250_fixed_scan"]),
        )

    def to_json(self) -> dict[str, Any]:
        return {
            "fixed_name": self.fixed_name,
            "moving_name": self.moving_name,
            "fixed_size_xyz": list(self.fixed_size_xyz),
            "fixed_to_lung250": np.asarray(self.fixed_to_lung250).tolist(),
            "moving_to_lung250": np.asarray(self.moving_to_lung250).tolist(),
            "lung250_fixed_scan": self.lung250_fixed_scan,
        }


def _apply(matrix: np.ndarray, points: np.ndarray) -> np.ndarray:
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def export_field(pair: RegisteredPair, target: TargetPair, chunk: int = 2_000_000) -> np.ndarray:
    """Learn2Reg displacement array, shape (X, Y, Z, 3), float32, voxel units."""
    if pair.direction != target.needed_direction:
        raise ValueError(
            f"Learn2Reg fixed scan is Lung250M {target.lung250_fixed_scan}; "
            f"use the {target.needed_direction} field, not {pair.direction}"
        )
    sx, sy, sz = target.fixed_size_xyz
    to_moving_index = np.linalg.inv(np.asarray(target.moving_to_lung250, dtype=np.float64))
    out = np.empty((sx, sy, sz, 3), dtype=np.float32)
    flat = out.reshape(-1, 3)
    total = sx * sy * sz
    for begin in range(0, total, chunk):
        stop = min(begin + chunk, total)
        flat_index = np.arange(begin, stop)
        i, rest = np.divmod(flat_index, sy * sz)
        j, k = np.divmod(rest, sz)
        p = np.stack([i, j, k], axis=1).astype(np.float64)
        q = _apply(np.asarray(target.fixed_to_lung250, dtype=np.float64), p)
        m = pair.map_points(q)
        flat[begin:stop] = (_apply(to_moving_index, m) - p).astype(np.float32)
    return out


def write_nifti(disp: np.ndarray, path: Path, spacing_xyz: tuple[float, float, float]) -> None:
    """Write (X, Y, Z, 3) so that nibabel reads it back with that exact shape.

    A SimpleITK vector image would be stored as 5-D (X, Y, Z, 1, 3), which the
    Learn2Reg shape check refuses, so the components go in the fourth dimension.
    """
    import SimpleITK as sitk

    if disp.ndim != 4 or disp.shape[3] != 3:
        raise ValueError("displacement must have shape (X, Y, Z, 3)")
    array = np.ascontiguousarray(np.transpose(disp, (3, 2, 1, 0)), dtype=np.float32)
    image = sitk.GetImageFromArray(array, isVector=False)  # size (X, Y, Z, 3)
    image.SetSpacing((*(float(v) for v in spacing_xyz), 1.0))
    path.parent.mkdir(parents=True, exist_ok=True)
    sitk.WriteImage(image, str(path), useCompression=True)


def read_nifti(path: Path) -> np.ndarray:
    import SimpleITK as sitk

    array = sitk.GetArrayFromImage(sitk.ReadImage(str(path)))  # (3, Z, Y, X)
    return np.ascontiguousarray(np.transpose(array, (3, 2, 1, 0)))


def l2r_tre(
    fixed_points: np.ndarray, moving_points: np.ndarray, disp: np.ndarray, spacing_moving
) -> np.ndarray:
    """Learn2Reg's ``compute_tre``: points are voxel indices, error in mm."""
    fixed_points = np.asarray(fixed_points, dtype=np.float64)
    sampled = np.stack([map_coordinates(disp[..., c], fixed_points.T) for c in range(3)], axis=1)
    warped = fixed_points + sampled
    return np.linalg.norm((warped - moving_points) * np.asarray(spacing_moving), axis=1)


def l2r_points(target: TargetPair, lung250_fixed: np.ndarray, lung250_moving: np.ndarray):
    """Lung250M-4B point pairs (fixed scan, moving scan) as Learn2Reg voxel indices."""
    to_fixed = np.linalg.inv(np.asarray(target.fixed_to_lung250, dtype=np.float64))
    to_moving = np.linalg.inv(np.asarray(target.moving_to_lung250, dtype=np.float64))
    return _apply(to_fixed, np.asarray(lung250_fixed)), _apply(
        to_moving, np.asarray(lung250_moving)
    )


def estimate_index_map(l2r_image: Any, lung250_image: Any) -> dict[str, Any]:
    """Rigid map from a Learn2Reg image's voxel index to a Lung250M-4B voxel index.

    Both images are cut from the same CT, so the map should be a shift plus the
    change of voxel size. Each image is placed at origin zero with its header
    spacing (Lung250M-4B at exactly 1 mm), and a rigid transform is fitted by
    Mattes mutual information. The rotation found is reported: anything beyond a
    fraction of a degree means the frames differ by more than a crop.
    """
    import SimpleITK as sitk

    fixed = sitk.Cast(lung250_image, sitk.sitkFloat32)
    fixed.SetOrigin((0.0, 0.0, 0.0))
    fixed.SetSpacing((1.0, 1.0, 1.0))
    fixed.SetDirection((1, 0, 0, 0, 1, 0, 0, 0, 1))
    moving = sitk.Cast(l2r_image, sitk.sitkFloat32)
    l2r_spacing = np.asarray(moving.GetSpacing(), dtype=np.float64)
    moving.SetOrigin((0.0, 0.0, 0.0))
    moving.SetDirection((1, 0, 0, 0, 1, 0, 0, 0, 1))

    initial = sitk.CenteredTransformInitializer(
        fixed, moving, sitk.Euler3DTransform(), sitk.CenteredTransformInitializerFilter.MOMENTS
    )
    method = sitk.ImageRegistrationMethod()
    method.SetMetricAsMattesMutualInformation(numberOfHistogramBins=50)
    method.SetMetricSamplingStrategy(method.RANDOM)
    method.SetMetricSamplingPercentage(0.05, seed=20261218)
    method.SetInterpolator(sitk.sitkLinear)
    method.SetOptimizerAsRegularStepGradientDescent(
        learningRate=2.0, minStep=1e-3, numberOfIterations=300, gradientMagnitudeTolerance=1e-8
    )
    method.SetOptimizerScalesFromPhysicalShift()
    method.SetShrinkFactorsPerLevel([4, 2, 1])
    method.SetSmoothingSigmasPerLevel([2.0, 1.0, 0.0])
    method.SetInitialTransform(initial, inPlace=False)
    transform = method.Execute(fixed, moving)
    # The fitted transform maps Lung250M mm (fixed) to Learn2Reg mm (moving).
    affine = sitk.Euler3DTransform(sitk.CompositeTransform(transform).GetNthTransform(0))
    rotation = np.asarray(affine.GetMatrix(), dtype=np.float64).reshape(3, 3)
    centre = np.asarray(affine.GetCenter(), dtype=np.float64)
    shift = np.asarray(affine.GetTranslation(), dtype=np.float64)
    # y = R (x - c) + c + t, so x = R^T (y - c - t) + c; y = spacing * index.
    inverse = rotation.T
    matrix = np.eye(4)
    matrix[:3, :3] = inverse @ np.diag(l2r_spacing)
    matrix[:3, 3] = centre - inverse @ (centre + shift)
    angle = float(np.degrees(np.arccos(np.clip((np.trace(rotation) - 1.0) / 2.0, -1.0, 1.0))))
    return {
        "index_to_lung250": matrix,
        "rotation_deg": angle,
        "metric": float(method.GetMetricValue()),
        "l2r_spacing_xyz": l2r_spacing.tolist(),
    }


MAX_ROTATION_DEG = 0.5
PAIRING_MARGIN = 1.2


def pick_pairing(fits: dict[str, tuple[float, float]]) -> str | None:
    """Which Lung250M-4B scan is the Learn2Reg fixed image.

    ``fits`` maps "_1" and "_2" to (summed Mattes metric, largest rotation in
    degrees) for that pairing. Mattes values are negative and lower is better.
    The same scan resampled matches far better than the other breathing phase,
    so the winner must beat the other by a factor of ``PAIRING_MARGIN`` and
    need almost no rotation. Otherwise the answer is None.
    """
    ranked = sorted(fits, key=lambda k: fits[k][0])
    best, other = ranked[0], ranked[1]
    metric, rotation = fits[best]
    if metric >= 0 or rotation >= MAX_ROTATION_DEG:
        return None
    if metric > PAIRING_MARGIN * fits[other][0]:
        return None
    return best


def load_registered_pair(fields: Path, records: Path, case: str, direction: str) -> RegisteredPair:
    """Read one direction from ``lung250_study.py`` output folders."""
    stem = f"lung250_{case}_{direction}"
    meta = json.loads((fields / f"{stem}.json").read_text(encoding="utf-8"))
    if not meta.get("complete"):
        raise ValueError(f"{stem} did not complete")
    record = json.loads((records / f"lung250_{case}.json").read_text(encoding="utf-8"))
    geometry = record["grid_geometry"]
    grid = Geometry(
        size_xyz=tuple(geometry["size_xyz"]),
        spacing_xyz=tuple(geometry["spacing_xyz"]),
        origin_xyz=tuple(geometry["origin_xyz"]),
        direction=tuple(geometry["direction"]),
    )
    if list(grid.size_xyz) != list(meta["grid_size_xyz"]):
        raise ValueError("field and record grids differ")
    with np.load(fields / f"{stem}.npz") as data:
        u_mean = data["u_mean"].astype(np.float64)
    return RegisteredPair(
        u_mean=u_mean,
        grid=grid,
        translation_xyz=np.asarray(record["translation_xyz_mm"], dtype=np.float64),
        direction=direction,
    )
