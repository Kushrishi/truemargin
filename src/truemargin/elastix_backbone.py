"""Second backbone: published elastix lung settings with an initial-offset ensemble.

The protocol is ``docs/open_lung_elastix_protocol.md``. The registration settings
are the ElastixModelZoo file ``Par0049_stdT-advanced.txt`` (Sokooti et al.,
MICCAI 2016), downloaded from a pinned commit and checked against its SHA-256.
Nothing in the file is tuned. Only the random seed, the thread count and the
switch that stops elastix writing a result image are set here.

The ensemble has nine members. Member ``k`` starts from a translation offset
``OFFSETS_MM[k]`` drawn once, uniformly in [-2, 2] mm per axis, with a fixed
seed, and uses elastix random seed ``RANDOM_SEED_BASE + k``. The offset is
applied by moving the moving image's origin by ``+d``: the image content at
physical point ``p`` of the shifted image is the original content at ``p - d``,
so a point that elastix maps to ``p`` lies at ``p - d`` in the original moving
frame and the member's displacement is ``u_elastix - d``.

The mean field and scalar spread use the same formula as the baseline
(``ensemble.summarize_fields``); a case is complete only when all nine members
are valid by the baseline's member rule (``ensemble.validate_member_field``).
"""

from __future__ import annotations

import hashlib
import tempfile
import time
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from truemargin import ensemble

ZOO_COMMIT = "da9f08f35ca3ff8cd6603559f8cc793ee6f91728"
PARAMETER_URL = (
    "https://raw.githubusercontent.com/SuperElastix/ElastixModelZoo/"
    f"{ZOO_COMMIT}/models/Par0049/Par0049_stdT-advanced.txt"
)
PARAMETER_SHA256 = "354a924e9d8d0ce1e0da8b5e75142695a5b215407671b6cd1b6d38394e602e26"
MEMBERS = 9
OFFSET_RANGE_MM = 2.0
OFFSET_SEED = 20261214
RANDOM_SEED_BASE = 1000
THREADS = 4
OFFSETS_MM = np.random.default_rng(OFFSET_SEED).uniform(
    -OFFSET_RANGE_MM, OFFSET_RANGE_MM, size=(MEMBERS, 3)
)


@dataclass(frozen=True)
class ElastixEnsembleResult:
    complete: bool
    u_mean: np.ndarray | None
    sigma: np.ndarray | None
    member_reasons: tuple[str, ...]
    member_mean_displacement_mm: np.ndarray
    member_seconds: tuple[float, ...]


def fetch_parameter_file(path: Path, attempts: int = 4) -> Path:
    """Download the pinned parameter file and refuse it if the hash differs."""
    last: Exception | None = None
    data = b""
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(PARAMETER_URL, timeout=120) as response:  # noqa: S310
                data = response.read()
            break
        except Exception as exc:  # pragma: no cover - network
            last = exc
            time.sleep(10 * (attempt + 1))
    else:  # pragma: no cover - network
        raise RuntimeError(f"parameter file download failed: {last}")
    digest = hashlib.sha256(data).hexdigest()
    if digest != PARAMETER_SHA256:
        raise RuntimeError(f"parameter file hash mismatch: {digest} != {PARAMETER_SHA256}")
    path.write_bytes(data)
    return path


def _itk_image(array_zyx: np.ndarray, spacing_xyz: tuple[float, ...], origin_xyz) -> object:
    import itk

    image = itk.image_from_array(np.ascontiguousarray(array_zyx, dtype=np.float32))
    image.SetSpacing([float(v) for v in spacing_xyz])
    image.SetOrigin([float(v) for v in origin_xyz])
    return image


def register_member(
    fixed_zyx: np.ndarray,
    moving_zyx: np.ndarray,
    *,
    spacing: tuple[float, ...],
    parameter_file: Path,
    offset_xyz: np.ndarray,
    random_seed: int,
) -> np.ndarray:
    """One elastix registration; returns the displacement field (3, z, y, x), x first.

    Both inputs live on the analysis grid (origin 0, identity direction). The
    field maps a fixed grid point ``x`` to ``x + u(x)`` in the moving grid frame.
    """
    try:
        import itk
    except ImportError as exc:
        raise ImportError(
            "itk-elastix is not installed. Install the elastix extra: "
            'pip install "truemargin[elastix]"'
        ) from exc

    fixed = _itk_image(fixed_zyx, spacing, (0.0, 0.0, 0.0))
    moving = _itk_image(moving_zyx, spacing, tuple(float(v) for v in offset_xyz))
    parameters = itk.ParameterObject.New()
    parameters.AddParameterFile(str(parameter_file))
    parameters.SetParameter(0, "RandomSeed", str(int(random_seed)))
    parameters.SetParameter(0, "WriteResultImage", "false")
    _, transform = itk.elastix_registration_method(
        fixed,
        moving,
        parameter_object=parameters,
        log_to_console=False,
        number_of_threads=THREADS,
    )
    with tempfile.TemporaryDirectory() as scratch:
        field = np.asarray(
            itk.transformix_deformation_field(moving, transform, output_directory=scratch),
            dtype=np.float64,
        )
    if field.shape != (*fixed_zyx.shape, 3):
        raise ValueError(f"deformation field shape {field.shape} != {(*fixed_zyx.shape, 3)}")
    field = field - np.asarray(offset_xyz, dtype=np.float64)
    return np.ascontiguousarray(np.moveaxis(field, -1, 0))


def run_elastix_ensemble(
    fixed_zyx: np.ndarray,
    moving_zyx: np.ndarray,
    *,
    spacing: tuple[float, ...],
    crop_diagonal_mm: float,
    parameter_file: Path,
    members: int = MEMBERS,
) -> ElastixEnsembleResult:
    """Run the nine-member offset ensemble; a failed member makes the case incomplete."""
    if fixed_zyx.shape != moving_zyx.shape or fixed_zyx.ndim != 3:
        raise ValueError("fixed and moving must be 3-D arrays of identical shape")
    expected_shape = (3, *fixed_zyx.shape)
    fields_ok = 0
    reasons: list[str] = []
    means: list[float] = []
    seconds: list[float] = []
    kept: list[np.ndarray] = []
    for k in range(members):
        t0 = time.time()
        try:
            field = register_member(
                fixed_zyx,
                moving_zyx,
                spacing=spacing,
                parameter_file=parameter_file,
                offset_xyz=OFFSETS_MM[k],
                random_seed=RANDOM_SEED_BASE + k,
            )
        except Exception as exc:
            reasons.append(f"registration_exception:{type(exc).__name__}:{exc}")
            means.append(float("nan"))
            seconds.append(round(time.time() - t0, 1))
            continue
        seconds.append(round(time.time() - t0, 1))
        reason = ensemble.validate_member_field(
            field, expected_shape=expected_shape, crop_diagonal_mm=crop_diagonal_mm
        )
        means.append(
            float(np.sqrt(np.sum(field * field, axis=0)).mean())
            if field.shape == expected_shape and np.isfinite(field).all()
            else float("nan")
        )
        if reason is not None:
            reasons.append(reason)
            continue
        reasons.append("ok")
        kept.append(field.astype(np.float32))
        fields_ok += 1
    complete = fields_ok == members and all(r == "ok" for r in reasons)
    if not complete:
        return ElastixEnsembleResult(
            False, None, None, tuple(reasons), np.asarray(means), tuple(seconds)
        )
    u_mean, sigma = ensemble.summarize_fields_blockwise(kept)
    u_mean, sigma = u_mean.astype(np.float64), sigma.astype(np.float64)
    return ElastixEnsembleResult(
        True, u_mean, sigma, tuple(reasons), np.asarray(means), tuple(seconds)
    )
