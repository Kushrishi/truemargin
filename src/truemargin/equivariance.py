"""Transformation-equivariance uncertainty for the pretrained uniGradICON network.

The protocol is ``docs/open_lung_equivariance_protocol.md``. It replicates the
method of Tian, Hu and Iglesias (NeurIPS 2026, arXiv 2509.23355): perturb the
moving image with a known transform ``tau_n``, register again, map each
prediction back to the original frame (``g_n = tau_n o phi_n``), and use the
spread of the ``g_n`` as the uncertainty. Their Appendix C.1 settings are used
as published, in voxels of TrueMargin's 2 mm analysis grid:

* ``translation``: ``t ~ U(-1%, 1%)`` of the grid shape, per axis.
* ``bspline``: control points 10 voxels apart, each displacement component
  ``~ U(-12.5, 12.5)`` voxels, a cubic B-spline with the control values as coefficients (no
  prefilter, so the field never exceeds the control range).

``N = 50`` members per arm. Their scalar is ``u = sqrt(tr S)`` with ``1/N``
normalisation; the baseline spread ``sigma`` used here is ``u / sqrt(3)``, a
constant factor, so every rank-based outcome is the same.

Field conventions (analysis grid, origin 0, identity direction, millimetres):
the perturbation is a displacement field ``v`` with ``tau(p) = p + v(p)``. The
perturbed moving image is ``shifted(p) = moving(tau(p))``. The network maps a
fixed point ``x`` to ``phi(x)`` in the perturbed image, whose content there is
the original moving content at ``tau(phi(x))``. So the forward displacement in
the original frame is ``g(x) - x = (phi(x) - x) + v(phi(x))``. A translation by
``d`` in the earlier offset ensemble is ``v = -d`` everywhere.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import ensemble

ARMS = ("translation", "bspline")
MEMBERS = 50
SEED = 20261216
TRANSLATION_FRACTION = 0.01
BSPLINE_SPACING_VOXELS = 10
BSPLINE_MAX_VOXELS = 12.5


def _rng(arm: str, member: int) -> np.random.Generator:
    return np.random.default_rng([SEED, ARMS.index(arm), member])


def perturbation(arm: str, member: int, shape_zyx: tuple[int, ...], spacing_xyz) -> np.ndarray:
    """Displacement ``v`` of member ``member``, shaped (3, z, y, x), x component first, in mm."""
    if arm not in ARMS:
        raise ValueError(f"unknown arm {arm!r}")
    if not 0 <= member < MEMBERS:
        raise ValueError("member out of range")
    spacing = np.asarray(spacing_xyz, dtype=np.float64)
    shape = tuple(int(n) for n in shape_zyx)
    rng = _rng(arm, member)
    if arm == "translation":
        size_xyz = np.asarray(shape[::-1], dtype=np.float64)
        t_voxels = rng.uniform(-1.0, 1.0, 3) * TRANSLATION_FRACTION * size_xyz
        field = np.empty((3, *shape), dtype=np.float64)
        for axis in range(3):
            field[axis] = t_voxels[axis] * spacing[axis]
        return field
    from scipy.ndimage import map_coordinates

    control_shape = tuple((n - 1) // BSPLINE_SPACING_VOXELS + 2 for n in shape)
    control = rng.uniform(-BSPLINE_MAX_VOXELS, BSPLINE_MAX_VOXELS, (3, *control_shape))
    coords = np.meshgrid(
        *(np.arange(n, dtype=np.float64) / BSPLINE_SPACING_VOXELS for n in shape), indexing="ij"
    )
    field = np.empty((3, *shape), dtype=np.float64)
    for axis in range(3):
        field[axis] = (
            map_coordinates(control[axis], coords, order=3, mode="nearest", prefilter=False)
            * spacing[axis]
        )
    return field


def _voxel_coords(points_mm_xyz: np.ndarray, spacing: np.ndarray) -> np.ndarray:
    """(3, ...) physical x, y, z positions -> (3, ...) z, y, x voxel coordinates."""
    return np.stack([points_mm_xyz[axis] / spacing[axis] for axis in (2, 1, 0)])


def identity_mm(shape_zyx: tuple[int, ...], spacing_xyz) -> np.ndarray:
    spacing = np.asarray(spacing_xyz, dtype=np.float64)
    z, y, x = np.meshgrid(*(np.arange(n, dtype=np.float64) for n in shape_zyx), indexing="ij")
    return np.stack([x * spacing[0], y * spacing[1], z * spacing[2]])


def perturb_image(moving_zyx: np.ndarray, v: np.ndarray, spacing_xyz) -> np.ndarray:
    """``shifted(p) = moving(p + v(p))``, linear interpolation, nearest at the border."""
    from scipy.ndimage import map_coordinates

    spacing = np.asarray(spacing_xyz, dtype=np.float64)
    target = identity_mm(moving_zyx.shape, spacing) + v
    return map_coordinates(
        np.asarray(moving_zyx, dtype=np.float64),
        _voxel_coords(target, spacing),
        order=1,
        mode="nearest",
    )


def original_frame(phi_disp: np.ndarray, v: np.ndarray, spacing_xyz) -> np.ndarray:
    """``g(x) - x = (phi(x) - x) + v(phi(x))``, all (3, z, y, x), x first, mm."""
    from scipy.ndimage import map_coordinates

    spacing = np.asarray(spacing_xyz, dtype=np.float64)
    shape = phi_disp.shape[1:]
    coords = _voxel_coords(identity_mm(shape, spacing) + phi_disp, spacing)
    v_at = np.stack(
        [map_coordinates(v[axis], coords, order=1, mode="nearest") for axis in range(3)]
    )
    return phi_disp + v_at


def network_forward(net: Any) -> Callable[[np.ndarray, np.ndarray, tuple], np.ndarray]:
    """``register(fixed_hu, shifted_hu, spacing) -> phi(x) - x`` on the fixed grid, (3, z, y, x)."""

    def register(fixed_hu: np.ndarray, shifted_hu: np.ndarray, spacing: tuple) -> np.ndarray:
        import icon_registration.itk_wrapper as wrapper
        import unigradicon

        from truemargin import unigradicon_backbone as ub

        fixed = ub._itk_image(fixed_hu, spacing, (0.0, 0.0, 0.0))
        moving = ub._itk_image(shifted_hu, spacing, (0.0, 0.0, 0.0))
        phi_ab, _ = wrapper.register_pair(
            net,
            unigradicon.preprocess(moving, "ct"),
            unigradicon.preprocess(fixed, "ct"),
            finetune_steps=None,
        )
        return np.moveaxis(ub._field_on(phi_ab, fixed), -1, 0)

    return register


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
    """All members of one arm. Fields are kept as on-disk arrays and summarised
    with the unchanged blockwise mean/RMS formula; a member is kept only if it
    passes the baseline member rule. Returns the summary and per-member notes."""
    shape = fixed_hu_zyx.shape
    expected = (3, *shape)
    scratch.mkdir(parents=True, exist_ok=True)
    kept: list[np.ndarray] = []
    reasons: list[str] = []
    means: list[float | None] = []
    seconds: list[float] = []
    for k in range(members):
        t0 = time.time()
        try:
            v = perturbation(arm, k, shape, spacing)
            shifted = perturb_image(moving_hu_zyx, v, spacing)
            phi = register(fixed_hu_zyx, shifted, spacing)
            field = original_frame(np.asarray(phi, dtype=np.float64), v, spacing)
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
        stored = np.lib.format.open_memmap(
            scratch / f"member_{k:02d}.npy", mode="w+", dtype=np.float32, shape=expected
        )
        stored[...] = field
        stored.flush()
        del stored
        kept.append(np.load(scratch / f"member_{k:02d}.npy", mmap_mode="r"))
    complete = len(kept) == members
    u_mean = sigma = None
    if complete:
        u_mean, sigma = ensemble.summarize_fields_blockwise(kept)
        u_mean = np.asarray(u_mean, dtype=np.float64)
        sigma = np.asarray(sigma, dtype=np.float64)
    return {
        "complete": complete,
        "u_mean": u_mean,
        "sigma": sigma,
        "member_reasons": reasons,
        "member_mean_displacement_mm": means,
        "member_seconds": seconds,
    }
