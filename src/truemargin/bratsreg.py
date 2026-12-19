"""BraTS-Reg equal-cost study: files, landmark readings and per-case scores.

The protocol is ``docs/bratsreg_equal_cost_protocol.md``. Nothing here downloads
data. The archive is the BraTS-Reg training set on Zenodo (record 14642405,
CC BY-ND 4.0, challenge terms: cite, do not redistribute). Only per-case
summaries without coordinates leave the machine that runs the study.

Frames. Each case has a pre-operative scan (``_00_``) and a follow-up scan
(``_01_``). The follow-up scan is fixed and the pre-operative scan moving, as in
the challenge. Both images must share one grid. Landmarks are turned into
zero-based continuous voxel indices (x, y, z) of their own image under one of
three readings; the working frame is ``index * spacing`` (origin 0, identity
direction), the frame of ``comparators.sample_vector_physical``.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np

from truemargin import combined_ranker, comparators
from truemargin import elastix_backbone as eb
from truemargin import equivariance as eq

ZENODO_RECORD = "14642405"
ZIP_NAME = "BraTSReg_Training_Data.zip"
ZIP_URL = f"https://zenodo.org/records/{ZENODO_RECORD}/files/{ZIP_NAME}?download=1"
ZIP_BYTES = 3_722_386_869
ZIP_MD5 = "3a3026d6b8de4699b22e6edf0472bdd2"
EXPECTED_CASES = 140

SEQUENCE = "t1ce"
MOVING_SCAN = "00"  # pre-operative
FIXED_SCAN = "01"  # follow-up
READINGS = ("voxel0", "voxel1", "physical")
ADMISSIBLE_SHARE = 0.95
ARMS = ("offset9", "translation9")
MEMBERS = eb.MEMBERS
SCORES = ("tian9", "tm9", "tm9_spread", "tian9_combined")
# score -> (arm whose spread/ICE/error it uses, uses ICE)
SCORE_SOURCES = {
    "tian9": ("translation9", False),
    "tm9": ("offset9", True),
    "tm9_spread": ("offset9", False),
    "tian9_combined": ("translation9", True),
}

_CASE = re.compile(r"BraTSReg_(\d+)")
_SCAN = re.compile(r"BraTSReg_\d+_(\d\d)_")


def classify(name: str) -> tuple[str, str, str] | None:
    """(case, scan, kind) of one archive member, kind ``image`` or ``landmarks``."""
    if name.endswith("/") or "__MACOSX" in name:
        return None
    base = name.rsplit("/", 1)[-1]
    case = _CASE.search(base)
    scan = _SCAN.search(base)
    if case is None or scan is None:
        return None
    lower = base.lower()
    if lower.endswith(f"_{SEQUENCE}.nii.gz") or lower.endswith(f"_{SEQUENCE}.nii"):
        kind = "image"
    elif lower.endswith(".csv") and "landmark" in lower:
        kind = "landmarks"
    else:
        return None
    return f"BraTSReg_{int(case.group(1)):03d}", scan.group(1), kind


@dataclass(frozen=True)
class CaseFiles:
    case: str
    fixed_image: str
    moving_image: str
    fixed_landmarks: str
    moving_landmarks: str


def cases_from_listing(names: Iterable[str]) -> tuple[list[CaseFiles], dict[str, str]]:
    """Cases chosen by member name only, and the cases excluded with the reason."""
    found: dict[str, dict[tuple[str, str], list[str]]] = {}
    for name in names:
        parsed = classify(name)
        if parsed is None:
            continue
        case, scan, kind = parsed
        found.setdefault(case, {}).setdefault((scan, kind), []).append(name)
    cases: list[CaseFiles] = []
    excluded: dict[str, str] = {}
    for case in sorted(found):
        slots = found[case]
        need = [
            (FIXED_SCAN, "image"),
            (MOVING_SCAN, "image"),
            (FIXED_SCAN, "landmarks"),
            (MOVING_SCAN, "landmarks"),
        ]
        bad = [
            f"{s}:{k}x{len(slots.get((s, k), []))}"
            for s, k in need
            if len(slots.get((s, k), [])) != 1
        ]
        if bad:
            excluded[case] = "files:" + ",".join(bad)
            continue
        cases.append(
            CaseFiles(
                case,
                slots[(FIXED_SCAN, "image")][0],
                slots[(MOVING_SCAN, "image")][0],
                slots[(FIXED_SCAN, "landmarks")][0],
                slots[(MOVING_SCAN, "landmarks")][0],
            )
        )
    return cases, excluded


def _is_number(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return True


def read_landmarks(text: str) -> tuple[list[str], np.ndarray]:
    """Landmark ids and (n, 3) values from one CSV file.

    Columns named x, y and z (any case) are used when there is a header;
    otherwise the last three numeric columns. The id is the first column when it
    is not one of those three, else the row number.
    """
    rows = [
        [c.strip() for c in row]
        for row in csv.reader(io.StringIO(text))
        if any(c.strip() for c in row)
    ]
    if not rows:
        raise ValueError("empty landmark file")
    header = None if all(_is_number(c) for c in rows[0] if c) else [c.lower() for c in rows[0]]
    body = rows[1:] if header is not None else rows
    if header is not None and all(a in header for a in ("x", "y", "z")):
        cols = [header.index(a) for a in ("x", "y", "z")]
    else:
        numeric = [
            i for i in range(len(body[0])) if all(i < len(r) and _is_number(r[i]) for r in body)
        ]
        if len(numeric) < 3:
            raise ValueError("fewer than three numeric columns")
        cols = numeric[-3:]
    ids = [r[0] if 0 not in cols else str(k) for k, r in enumerate(body)]
    values = np.asarray([[float(r[c]) for c in cols] for r in body], dtype=np.float64)
    if values.ndim != 2 or values.shape[1] != 3 or not np.isfinite(values).all():
        raise ValueError("landmark values must be finite (n, 3)")
    return ids, values


def pair(
    fixed: tuple[list[str], np.ndarray], moving: tuple[list[str], np.ndarray]
) -> tuple[np.ndarray, np.ndarray]:
    """Pair rows by id when both files carry the same ids, else by order."""
    fixed_ids, fixed_values = fixed
    moving_ids, moving_values = moving
    if len(set(fixed_ids)) == len(fixed_ids) and set(fixed_ids) == set(moving_ids):
        order = [moving_ids.index(i) for i in fixed_ids]
        return fixed_values, moving_values[order]
    if len(fixed_ids) != len(moving_ids):
        raise ValueError(f"landmark counts differ: {len(fixed_ids)} != {len(moving_ids)}")
    return fixed_values, moving_values


def to_index(values: np.ndarray, reading: str, image: Any = None) -> np.ndarray:
    """Zero-based continuous voxel index (x, y, z) under one reading.

    ``physical`` needs the SimpleITK image to map millimetres to an index.
    """
    v = np.asarray(values, dtype=np.float64)
    if reading == "voxel0":
        return v.copy()
    if reading == "voxel1":
        return v - 1.0
    if reading == "physical":
        if image is None:
            raise ValueError("the physical reading needs the image")
        return np.asarray(
            [image.TransformPhysicalPointToContinuousIndex([float(c) for c in p]) for p in v],
            dtype=np.float64,
        )
    raise ValueError(f"unknown reading {reading!r}")


def brain_hits(index_xyz: np.ndarray, array_zyx: np.ndarray) -> int:
    """Landmarks whose nearest voxel lies inside the grid and is non-zero."""
    idx = np.rint(np.asarray(index_xyz, dtype=np.float64)).astype(np.int64)
    shape_xyz = np.asarray(array_zyx.shape[::-1])
    inside = np.all((idx >= 0) & (idx < shape_xyz), axis=1)
    hits = 0
    for (x, y, z), ok in zip(idx, inside, strict=True):
        if ok and array_zyx[z, y, x] != 0:
            hits += 1
    return hits


def admissible_readings(counts: dict[str, dict[str, int]]) -> list[str]:
    """Readings, in frozen order, with >= 95% brain hits in both scans, pooled over cases.

    ``counts[reading]`` holds ``fixed_hits``, ``moving_hits`` and ``landmarks``
    (per scan, summed over cases).
    """
    out = []
    for reading in READINGS:
        c = counts.get(reading)
        if not c or c["landmarks"] <= 0:
            continue
        share_f = c["fixed_hits"] / c["landmarks"]
        share_m = c["moving_hits"] / c["landmarks"]
        if share_f >= ADMISSIBLE_SHARE and share_m >= ADMISSIBLE_SHARE:
            out.append(reading)
    return out


def translation_offsets(shape_zyx: tuple[int, ...], spacing_xyz) -> np.ndarray:
    """Offsets ``d`` (9, 3) equal to members 0-8 of the published translation arm.

    A translation ``v`` moves content as ``shifted(p) = moving(p + v)``; the
    offset rule moves it as ``moving(p - d)``, so ``d = -v``.
    """
    out = np.empty((MEMBERS, 3), dtype=np.float64)
    for k in range(MEMBERS):
        # The translation draw depends on the grid shape only through its size,
        # so it is evaluated on the real shape but read at one voxel.
        v = eq.perturbation("translation", k, shape_zyx, spacing_xyz)
        out[k] = -v[:, 0, 0, 0]
        del v
    return out


def arm_offsets(arm: str, shape_zyx: tuple[int, ...], spacing_xyz) -> np.ndarray:
    if arm == "offset9":
        return np.asarray(eb.OFFSETS_MM, dtype=np.float64)
    if arm == "translation9":
        return translation_offsets(shape_zyx, spacing_xyz)
    raise ValueError(f"unknown arm {arm!r}")


def landmark_values(
    forward_mean: np.ndarray,
    sigma: np.ndarray,
    reverse_mean: np.ndarray,
    fixed_index_xyz: np.ndarray,
    moving_index_xyz: np.ndarray,
    spacing_xyz,
) -> dict[str, np.ndarray]:
    """Per-landmark error, spread and ICE in mm; NaN where a point leaves the grid."""
    spacing = np.asarray(spacing_xyz, dtype=np.float64)
    x = np.asarray(fixed_index_xyz, dtype=np.float64) * spacing
    y = np.asarray(moving_index_xyz, dtype=np.float64) * spacing
    n = len(x)
    error = np.full(n, np.nan)
    spread = np.full(n, np.nan)
    ice = np.full(n, np.nan)
    for i in range(n):
        p = x[i : i + 1]
        try:
            u = comparators.sample_vector_physical(forward_mean, p, spacing_xyz)
            error[i] = float(np.linalg.norm(p + u - y[i : i + 1]))
            spread[i] = float(comparators.sample_scalar_physical(sigma, p, spacing_xyz)[0])
            idx_zyx = (p / spacing)[:, ::-1]
            ice[i] = float(
                comparators.inverse_consistency_scores(
                    forward_mean, reverse_mean, idx_zyx, spacing_xyz
                )[0]
            )
        except ValueError:
            continue
    return {"error_mm": error, "spread_mm": spread, "ice_mm": ice}


def case_summary(
    arms: dict[str, dict[str, np.ndarray]], identity_error: np.ndarray
) -> dict[str, Any]:
    """Coordinate-free per-case summary under one reading: the only published values."""
    from truemargin import open_lung

    out: dict[str, Any] = {"landmarks": int(len(identity_error)), "scores": {}, "mean_error_mm": {}}
    finite_id = identity_error[np.isfinite(identity_error)]
    out["mean_error_mm"]["identity"] = float(finite_id.mean()) if finite_id.size else None
    for arm, values in arms.items():
        e = values["error_mm"]
        out["mean_error_mm"][arm] = float(np.nanmean(e)) if np.isfinite(e).any() else None
    for name in SCORES:
        arm, uses_ice = SCORE_SOURCES[name]
        v = arms[arm]
        keep = np.isfinite(v["error_mm"]) & np.isfinite(v["spread_mm"])
        if uses_ice:
            keep &= np.isfinite(v["ice_mm"])
        n = int(keep.sum())
        rho = None
        if n >= 4:
            score = (
                combined_ranker.score(v["spread_mm"][keep], v["ice_mm"][keep])
                if uses_ice
                else v["spread_mm"][keep]
            )
            rho = open_lung.case_metrics(v["error_mm"][keep], score)["rho"]
        out["scores"][name] = {"rho": rho, "landmarks_used": n}
    return out
