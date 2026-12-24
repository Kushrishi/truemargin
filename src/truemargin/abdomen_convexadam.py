"""Frozen choices for ``docs/abdomen_second_family_plan.md``.

One more registration method on the abdomen tuning half, after the eight elastix
settings missed the bar. The pass rule is the one step 1 used
(``abdomen_good.step1_outcome``). This module turns ConvexAdam's output into the
x/y/z millimetre field the scoring code reads. It reads no image and no landmark.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import abdomen_good as ag

VERSION = "0.2.0"
WHEEL_SHA256 = "7744b4f85e0636e640b9d06f9b2dd8857500ad8a96c6657afc8e82df47ce7db8"
SOURCE_COMMIT = "ed65c35d2ee4"  # the three files used here are identical in the wheel
# The package defaults, written out so that a changed default cannot change the run.
DEFAULTS: dict[str, Any] = {
    "mind_r": 1,
    "mind_d": 2,
    "lambda_weight": 1.25,
    "grid_sp": 6,
    "selected_niter": 80,
    "selected_smooth": 0,
    "grid_sp_adam": 2,
    "ic": True,
}
SEED = 20261219
REPEAT_CASES = ("case1", "case7")


@dataclass(frozen=True)
class Setting:
    search: int  # disp_hw: half-width of the search, in coarse cells of 6 voxels
    mask: bool

    @property
    def name(self) -> str:
        return f"convexadam-hw{self.search}{'+mask' if self.mask else ''}"

    @property
    def cost(self) -> tuple[int, int]:
        return (self.search, int(self.mask))


SETTINGS = tuple(Setting(s, m) for s in (4, 6) for m in (False, True))


def pad_to_multiple(volume: np.ndarray, multiple: int = DEFAULTS["grid_sp"]) -> np.ndarray:
    """Repeat the last plane of each axis until its length divides by ``multiple``.

    ConvexAdam drops the remainder when it builds its coarse grid and then stretches
    the coarse field over the full image, which would misplace the field.
    """
    return np.pad(volume, [(0, -n % multiple) for n in volume.shape], mode="edge")


def to_physical(field_voxels: np.ndarray, spacing_xyz: Sequence[float]) -> np.ndarray:
    """(z, y, x, 3) displacement in voxels, z/y/x order, to (3, z, y, x) mm, x/y/z order."""
    field = np.asarray(field_voxels, dtype=np.float64)
    if field.ndim != 4 or field.shape[-1] != 3:
        raise ValueError(f"unexpected field shape {field.shape}")
    return np.moveaxis(field[..., ::-1] * np.asarray(spacing_xyz, dtype=np.float64), -1, 0)


def register(
    convex_adam_pt: Callable[..., np.ndarray],
    fixed_zyx: np.ndarray,
    moving_zyx: np.ndarray,
    spacing_xyz: Sequence[float],
    setting: Setting,
    masks: tuple[Path, Path] | None = None,
    **extra: Any,
) -> np.ndarray:
    """Displacement field (fixed to moving, mm, x/y/z first) on the fixed grid."""
    if fixed_zyx.shape != moving_zyx.shape or fixed_zyx.ndim != 3:
        raise ValueError("images must be 3-D and share one grid")
    if setting.mask != (masks is not None):
        raise ValueError("masks must be given exactly when the setting uses them")
    options = {**DEFAULTS, "disp_hw": setting.search, "use_mask": setting.mask, **extra}
    if masks is not None:
        options.update(path_fixed_mask=masks[0], path_moving_mask=masks[1])
    raw = convex_adam_pt(pad_to_multiple(fixed_zyx), pad_to_multiple(moving_zyx), **options)
    nz, ny, nx = fixed_zyx.shape
    field = to_physical(raw, spacing_xyz)[:, :nz, :ny, :nx]
    if field.shape != (3, *fixed_zyx.shape):
        raise ValueError(f"field shape {field.shape} does not cover the image")
    if not np.isfinite(field).all():
        raise ValueError("field has non-finite values")
    return field


def select(errors: Mapping[str, Sequence[float | None]], lung_median: float) -> dict[str, Any]:
    """Step 1's selection rule and bars, applied to the four settings."""
    by_name = {s.name: s for s in SETTINGS}
    if set(errors) != set(by_name):
        raise ValueError("need errors for exactly the four frozen settings")
    medians: dict[str, float] = {}
    excluded = []
    for name, values in errors.items():
        kept = [v for v in values if v is not None]
        if not kept or (len(values) - len(kept)) / len(values) > ag.MAX_FAILED_SHARE:
            excluded.append(name)
        else:
            medians[name] = float(np.median(kept))
    chosen = None
    if medians:
        best = min(medians.values())
        tied = [n for n, m in medians.items() if m <= best + ag.TIE_MM]
        chosen = min(tied, key=lambda n: by_name[n].cost)
    median = medians[chosen] if chosen else None
    return {
        "chosen": chosen,
        "chosen_median_mm": median,
        "medians": medians,
        "excluded": sorted(excluded),
        "lung_setting_median_mm": lung_median,
        "gain_over_lung_setting": None if median is None else 1.0 - median / lung_median,
        "outcome": ag.step1_outcome(median, lung_median),
    }
