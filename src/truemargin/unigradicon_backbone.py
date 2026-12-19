"""Third backbone: the pretrained uniGradICON registration network, offset ensemble.

The protocol is ``docs/open_lung_learned_protocol.md``. uniGradICON (Tian et al.,
MICCAI 2024; package ``unigradicon==1.0.6``, MIT licence) is a registration
network pretrained on many datasets, lung CT among them. It is used as
published: the packaged weights (checked by SHA-256), the package's CT
preprocessing (clamp to -1000..1000 HU, rescale to 0..1) and its
``register_pair`` call, with instance optimization switched off
(``finetune_steps=None``) because the 50-step default needed more than 13 GB
and over 25 minutes per registration on a 4-vCPU runner.

The ensemble mirrors the elastix study: nine members, member ``k`` translates
the moving image content by ``OFFSETS_MM[k]`` (the same offsets as the elastix
study; linear interpolation, because the network ignores the image origin).
One ``register_pair`` call gives both directions, so the forward and reverse
ensembles come from the same nine calls. The network itself is
deterministic; the offsets are the only source of spread.

Field conventions (the analysis grid has origin 0 and identity direction):

* ``phi_AB`` maps a fixed point ``x`` to a point of the shifted moving image,
  whose content at ``p`` is the original moving content at ``p - d``. So the
  forward displacement is ``phi_AB(x) - x - d``.
* ``phi_BA`` maps a point of the shifted moving image to the fixed image. An
  original moving grid point ``y`` sits at ``y + d`` there, so the reverse
  displacement on the moving grid is ``phi_BA(y + d) - y``. It is evaluated on
  a lattice with origin ``d`` (points ``y + d``), where the filter returns
  ``phi_BA(y + d) - (y + d)``, so ``d`` is added back.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import elastix_backbone as eb
from truemargin import ensemble

PACKAGE_VERSION = "1.0.6"
WEIGHTS_URL = (
    "https://github.com/uncbiag/uniGradICON/releases/download/"
    "unigradicon_weights/Step_2_final.trch"
)
WEIGHTS_SHA256 = "1fcfa02214540915cad7b768570add2b4247c22c516d75a21e0e8258f50254a6"
MEMBERS = eb.MEMBERS
OFFSETS_MM = eb.OFFSETS_MM
HU_SHIFT_IF_NONNEGATIVE = -1024.0


def hu_shift(image_minimum: float) -> float:
    """Intensity shift to Hounsfield units, fixed before outcomes.

    Some Lung-DIR-QA images are stored without negative values (minimum 0 or
    24), the usual sign of an unsigned DICOM store with rescale intercept
    -1024. Those get -1024; images that already contain negative values are
    taken as HU unchanged.
    """
    return HU_SHIFT_IF_NONNEGATIVE if image_minimum >= 0.0 else 0.0


def check_weights(path: Path) -> None:
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != WEIGHTS_SHA256:
        raise RuntimeError(f"uniGradICON weights hash mismatch: {digest} != {WEIGHTS_SHA256}")


def load_network(weights: Path) -> Any:
    try:
        import unigradicon
    except ImportError as exc:
        raise ImportError(
            "unigradicon is not installed. Install the unigradicon extra: "
            'pip install "truemargin[unigradicon]"'
        ) from exc

    check_weights(weights)
    return unigradicon.get_unigradicon(weights_location=str(weights))


def _itk_image(array_zyx: np.ndarray, spacing_xyz: tuple[float, ...], origin_xyz) -> Any:
    import itk

    image = itk.image_from_array(np.ascontiguousarray(array_zyx, dtype=np.float32))
    image.SetSpacing([float(v) for v in spacing_xyz])
    image.SetOrigin([float(v) for v in origin_xyz])
    return image


def _field_on(transform: Any, reference: Any) -> np.ndarray:
    """Displacement ``T(p) - p`` at every voxel of ``reference``, shaped (z, y, x, 3)."""
    import itk

    vector = itk.Vector[itk.F, 3]
    field_type = itk.Image[vector, 3]
    filt = itk.TransformToDisplacementFieldFilter[field_type, itk.D].New()
    filt.SetTransform(transform)
    filt.SetReferenceImage(reference)
    filt.SetUseReferenceImage(True)
    filt.Update()
    return np.asarray(itk.array_from_image(filt.GetOutput()), dtype=np.float64)


def register_member(
    net: Any,
    fixed_hu_zyx: np.ndarray,
    moving_hu_zyx: np.ndarray,
    *,
    spacing: tuple[float, ...],
    offset_xyz: np.ndarray,
    modality: str = "ct",
) -> tuple[np.ndarray, np.ndarray]:
    """One network registration; returns (forward, reverse) fields, each (3, z, y, x), x first.

    ``modality`` is passed to the package's ``preprocess`` (``"ct"`` in every
    lung, abdomen and liver study; ``"mri"`` in the BraTS-Reg study).
    """
    import icon_registration.itk_wrapper as wrapper
    import unigradicon
    from scipy.ndimage import shift as nd_shift

    d = np.asarray(offset_xyz, dtype=np.float64)
    # The network works on voxel arrays and ignores the image origin, so the
    # offset moves the content: shifted(p) = moving(p - d), linear interpolation.
    shifted = nd_shift(
        np.asarray(moving_hu_zyx, dtype=np.float64),
        shift=(d[::-1] / np.asarray(spacing, dtype=np.float64)[::-1]),
        order=1,
        mode="nearest",
    )
    fixed = _itk_image(fixed_hu_zyx, spacing, (0.0, 0.0, 0.0))
    moving = _itk_image(shifted, spacing, (0.0, 0.0, 0.0))
    fixed_pre = unigradicon.preprocess(fixed, modality)
    moving_pre = unigradicon.preprocess(moving, modality)
    phi_ab, phi_ba = wrapper.register_pair(net, moving_pre, fixed_pre, finetune_steps=None)
    forward = _field_on(phi_ab, fixed) - d
    reverse_lattice = _itk_image(np.zeros_like(fixed_hu_zyx), spacing, tuple(d))
    reverse = _field_on(phi_ba, reverse_lattice) + d
    expected = (*fixed_hu_zyx.shape, 3)
    if forward.shape != expected or reverse.shape != expected:
        raise ValueError(f"field shapes {forward.shape}, {reverse.shape} != {expected}")
    return (
        np.ascontiguousarray(np.moveaxis(forward, -1, 0)),
        np.ascontiguousarray(np.moveaxis(reverse, -1, 0)),
    )


@dataclass(frozen=True)
class DirectionResult:
    complete: bool
    u_mean: np.ndarray | None
    sigma: np.ndarray | None
    member_reasons: tuple[str, ...]
    member_mean_displacement_mm: tuple[float, ...]


def _summarize(fields: list[np.ndarray], reasons: list[str], means: list[float]):
    complete = len(fields) == MEMBERS and all(r == "ok" for r in reasons)
    if not complete:
        return DirectionResult(False, None, None, tuple(reasons), tuple(means))
    u_mean, sigma = ensemble.summarize_fields_blockwise(fields)
    return DirectionResult(
        True,
        u_mean.astype(np.float64),
        sigma.astype(np.float64),
        tuple(reasons),
        tuple(means),
    )


def run_unigradicon_ensemble(
    net: Any,
    fixed_hu_zyx: np.ndarray,
    moving_hu_zyx: np.ndarray,
    *,
    spacing: tuple[float, ...],
    crop_diagonal_mm: float,
    offsets_mm: np.ndarray | None = None,
    modality: str = "ct",
) -> tuple[DirectionResult, DirectionResult, list[float]]:
    """Nine offset members; returns forward and reverse summaries and member seconds.

    ``offsets_mm`` (nine rows, x y z) defaults to the frozen ``OFFSETS_MM``.
    """
    offsets = OFFSETS_MM if offsets_mm is None else np.asarray(offsets_mm, dtype=np.float64)
    if offsets.shape != (MEMBERS, 3):
        raise ValueError(f"offsets must be shaped ({MEMBERS}, 3)")
    expected_shape = (3, *fixed_hu_zyx.shape)
    kept: dict[str, list[np.ndarray]] = {"forward": [], "reverse": []}
    reasons: dict[str, list[str]] = {"forward": [], "reverse": []}
    means: dict[str, list[float]] = {"forward": [], "reverse": []}
    seconds: list[float] = []
    for k in range(MEMBERS):
        t0 = time.time()
        try:
            # ``modality`` is passed only when it is not the CT default, so the
            # call is unchanged for every earlier study.
            extra = {} if modality == "ct" else {"modality": modality}
            pair = register_member(
                net,
                fixed_hu_zyx,
                moving_hu_zyx,
                spacing=spacing,
                offset_xyz=offsets[k],
                **extra,
            )
        except Exception as exc:
            seconds.append(round(time.time() - t0, 1))
            for name in kept:
                reasons[name].append(f"registration_exception:{type(exc).__name__}:{exc}")
                means[name].append(float("nan"))
            continue
        seconds.append(round(time.time() - t0, 1))
        for name, field in zip(("forward", "reverse"), pair, strict=True):
            reason = ensemble.validate_member_field(
                field, expected_shape=expected_shape, crop_diagonal_mm=crop_diagonal_mm
            )
            finite = field.shape == expected_shape and np.isfinite(field).all()
            means[name].append(
                float(np.sqrt(np.sum(field * field, axis=0)).mean()) if finite else float("nan")
            )
            if reason is not None:
                reasons[name].append(reason)
                continue
            reasons[name].append("ok")
            kept[name].append(field.astype(np.float32))
    forward = _summarize(kept["forward"], reasons["forward"], means["forward"])
    reverse = _summarize(kept["reverse"], reasons["reverse"], means["reverse"])
    return forward, reverse, seconds
