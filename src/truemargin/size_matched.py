"""Size-matched test of the offset ensemble against the equivariance translation family.

The protocol is ``docs/size_matched_equivariance_protocol.md``. On the open lung
cases, 50 random translations (Tian, Hu and Iglesias, NeurIPS 2026) ranked
uniGradICON's error better than TrueMargin's nine fixed offsets. A translation
by ``d`` is the offset member ``v = -d``, so the two are one family and the gap
can only come from member count (50 vs 9) or range (up to 1% of the grid, about
2 to 5 mm, vs 2 mm). This module builds the two arms that separate them:

* ``translation50``: the published translation arm, unchanged
  (``equivariance.perturbation("translation", k, ...)``).
* ``offset50``: TrueMargin's offset rule at 50 members. Members 0 to 8 are the
  nine frozen offsets (``elastix_backbone.OFFSETS_MM``); members 9 to 49 are
  drawn uniformly in [-2, 2] mm per axis with ``default_rng([SEED, 2, k])``.
  Because the first nine members are the frozen offsets, the nine-member
  ensemble (``offset9``) is summarised from the same registrations.

Members are perturbed, registered and mapped back with the unchanged
``equivariance`` functions, kept by the baseline member rule and summarised with
the unchanged blockwise formula.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import elastix_backbone as eb
from truemargin import ensemble
from truemargin import equivariance as eq

ARMS = ("translation50", "offset50")
MEMBERS = 50
NESTED = 9
SEED = eq.SEED
OFFSET_RANGE_MM = 2.0
OFFSET_STREAM = 2


def offset_mm(member: int) -> np.ndarray:
    """Offset ``d`` (x, y, z, mm) of member ``member`` of ``offset50``."""
    if not 0 <= member < MEMBERS:
        raise ValueError("member out of range")
    if member < NESTED:
        return np.asarray(eb.OFFSETS_MM[member], dtype=np.float64)
    rng = np.random.default_rng([SEED, OFFSET_STREAM, member])
    return rng.uniform(-OFFSET_RANGE_MM, OFFSET_RANGE_MM, 3)


def perturbation(arm: str, member: int, shape_zyx: tuple[int, ...], spacing_xyz) -> np.ndarray:
    """Displacement ``v`` of one member, shaped (3, z, y, x), x component first, in mm."""
    if arm == "translation50":
        return eq.perturbation("translation", member, shape_zyx, spacing_xyz)
    if arm != "offset50":
        raise ValueError(f"unknown arm {arm!r}")
    d = offset_mm(member)
    shape = tuple(int(n) for n in shape_zyx)
    field = np.empty((3, *shape), dtype=np.float64)
    for axis in range(3):
        field[axis] = -d[axis]
    return field


def run_arm(
    register: Callable[[np.ndarray, np.ndarray, tuple], np.ndarray],
    arm: str,
    fixed_hu_zyx: np.ndarray,
    moving_hu_zyx: np.ndarray,
    *,
    spacing: tuple[float, ...],
    crop_diagonal_mm: float,
    scratch: Path,
    members: int = MEMBERS,
) -> dict[str, Any]:
    """All members of one arm. For ``offset50`` the first ``NESTED`` members are
    also summarised as ``offset9``; that ensemble is complete only if those nine
    members all pass."""
    shape = fixed_hu_zyx.shape
    expected = (3, *shape)
    scratch.mkdir(parents=True, exist_ok=True)
    stored: dict[int, Path] = {}
    reasons: list[str] = []
    means: list[float | None] = []
    seconds: list[float] = []
    for k in range(members):
        t0 = time.time()
        try:
            v = perturbation(arm, k, shape, spacing)
            shifted = eq.perturb_image(moving_hu_zyx, v, spacing)
            phi = register(fixed_hu_zyx, shifted, spacing)
            field = eq.original_frame(np.asarray(phi, dtype=np.float64), v, spacing)
        except Exception as exc:
            seconds.append(round(time.time() - t0, 1))
            reasons.append(f"registration_exception:{type(exc).__name__}:{exc}")
            means.append(None)
            continue
        seconds.append(round(time.time() - t0, 1))
        reason = ensemble.validate_member_field(
            field, expected_shape=expected, crop_diagonal_mm=crop_diagonal_mm
        )
        finite = field.shape == expected and bool(np.isfinite(field).all())
        means.append(float(np.sqrt(np.sum(field * field, axis=0)).mean()) if finite else None)
        if reason is not None:
            reasons.append(reason)
            continue
        reasons.append("ok")
        path = scratch / f"member_{k:02d}.npy"
        out = np.lib.format.open_memmap(path, mode="w+", dtype=np.float32, shape=expected)
        out[...] = field
        out.flush()
        del out
        stored[k] = path

    def summary(indices: range) -> dict[str, Any]:
        complete = all(k in stored for k in indices)
        u_mean = sigma = None
        if complete:
            fields = [np.load(stored[k], mmap_mode="r") for k in indices]
            u_mean, sigma = ensemble.summarize_fields_blockwise(fields)
            u_mean = np.asarray(u_mean, dtype=np.float64)
            sigma = np.asarray(sigma, dtype=np.float64)
        return {"complete": complete, "u_mean": u_mean, "sigma": sigma}

    ensembles = {arm: summary(range(members))}
    if arm == "offset50":
        ensembles["offset9"] = summary(range(min(NESTED, members)))
    return {
        "ensembles": ensembles,
        "member_reasons": reasons,
        "member_mean_displacement_mm": means,
        "member_seconds": seconds,
    }
