"""DIR-Lab 4DCT loader for the frozen elastix study (``docs/dirlab_elastix_protocol.md``).

The ten official packets stay on a private machine. This module checks their
hashes, finds the two extreme-phase 300-landmark members by name, reads the T50
(fixed) and T00 (moving) images with the qualified decoder, and maps landmark
rows to millimetres with the frozen convention (xyz - 1, then x spacing). Case
records written from it carry per-landmark values only, never coordinates.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import numpy as np

from truemargin.dirlab import (
    case_geometry,
    index_xyz_to_native_physical_mm,
    one_based_rl_ap_si_to_zero_based_index_xyz,
)
from truemargin.dirlab_reader import DirLabDecodeSpec, read_phase

COHORT = "dirlab"
CASES = tuple(f"case{n}" for n in range(1, 11))
# Amendment 1: case 7 had October pilot runs whose local files were not checked.
PRIMARY_CASES = tuple(c for c in CASES if c != "case7")
FIXED_PHASE, MOVING_PHASE = "T50", "T00"
LANDMARKS_PER_PHASE = 300

# research/DIRLAB_PREOUTCOME_QUALIFICATION_2026_10.md (acquired 2026-10-07).
ARCHIVE_SHA256 = {
    "case1": "5589732668c3694e46a3c0eda4ccaceb4e634de08c633bcfb0362644caf1287a",
    "case2": "237b9cf423967f86149c3680029b7c6afae5c3e9b315c91a00d43953362717c8",
    "case3": "824d9cb93891a5fd73835aae28cd3b21cdb22c81f552f5fb958a06c63b6c76fc",
    "case4": "cd5603cb2611911f04b188dd1f26f988d6740fe077dba02734b7f50b344bda0e",
    "case5": "6bf6afffcc01b0039f84c4f4ab4dd9aae9807d35b217196430697865a8dbddc2",
    "case6": "a48a87ff5feee9decd8f7e27e2053de904977406e1f74e21b1247de4c40de916",
    "case7": "8154f7f84ad927a135df11e6c10d5db8d2f7a92d346cf17978ed8069a569389a",
    "case8": "29b5f777a5798e72a1ec1a089e0f3d4ee690bcdc4b62a78b8f83882037a35743",
    "case9": "138282e9ce4ab55093611456776a7ef7baa042d2a53a8da0d37f2579a1611a57",
    "case10": "c402b0d3f99a1fe470e758816a3f4d1f07248ac8f34bc0cf83cea239c6e410f0",
}

_CASE = re.compile(r"case(10|[1-9])")


def case_number(case: str) -> int:
    found = _CASE.fullmatch(case)
    if not found:
        raise ValueError(f"not a DIR-Lab case id: {case!r}")
    return int(found.group(1))


def archive_path(archives: Path, case: str) -> Path:
    return archives / f"Case{case_number(case)}Pack.zip"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_archive(archives: Path, case: str) -> str:
    path = archive_path(archives, case)
    got = sha256_file(path)
    if got != ARCHIVE_SHA256[case]:
        raise ValueError(f"{path.name}: SHA-256 {got} does not match the recorded packet")
    return got


def decode_spec(case: str) -> DirLabDecodeSpec:
    case_id = f"4DCT{case_number(case)}"
    return DirLabDecodeSpec(
        case_id,
        case_geometry(case_id).size_xyz,
        "int16",
        "little",
        "x-fastest-zyx",
        "raw-documented-RL-AP-SI",
    )


def landmark_members(names: list[str]) -> dict[str, str]:
    """Pick the one 300-landmark text member per extreme phase, by name only.

    A member qualifies when its lower-case base name ends in ``.txt``, contains
    ``300`` and contains the phase token (``t00`` or ``t50``) not followed by
    another digit. Anything other than exactly one match per phase is an error,
    raised before any member is opened.
    """
    found: dict[str, list[str]] = {FIXED_PHASE: [], MOVING_PHASE: []}
    for name in names:
        base = name.rsplit("/", 1)[-1].lower()
        if not base.endswith(".txt") or "300" not in base:
            continue
        for phase in found:
            if re.search(rf"{phase.lower()}(?!\d)", base):
                found[phase].append(name)
    for phase, matches in found.items():
        if len(matches) != 1:
            raise ValueError(f"expected one 300-landmark member for {phase}, found {matches}")
    return {phase: matches[0] for phase, matches in found.items()}


def parse_landmarks(text: str) -> np.ndarray:
    """Rows of three numbers (tabs, spaces or commas); blank lines are skipped."""
    rows = []
    for line in text.splitlines():
        parts = [p for p in re.split(r"[\s,]+", line.strip()) if p]
        if not parts:
            continue
        if len(parts) != 3:
            raise ValueError(f"landmark row does not have three values: {line!r}")
        rows.append([float(p) for p in parts])
    values = np.asarray(rows, dtype=np.float64)
    if values.shape != (LANDMARKS_PER_PHASE, 3):
        raise ValueError(f"expected {LANDMARKS_PER_PHASE} landmark rows, got {values.shape}")
    return values


def to_image(array_zyx: np.ndarray, spacing_xyz: tuple[float, float, float]) -> Any:
    """Float image in an origin-zero, identity-direction frame."""
    import SimpleITK as sitk

    image = sitk.GetImageFromArray(np.asarray(array_zyx, dtype=np.float32))
    image.SetSpacing(tuple(float(v) for v in spacing_xyz))
    image.SetOrigin((0.0, 0.0, 0.0))
    return image


def rows_to_mm(rows: np.ndarray, case: str) -> np.ndarray:
    geometry = case_geometry(f"4DCT{case_number(case)}")
    index = one_based_rl_ap_si_to_zero_based_index_xyz(rows, size_xyz=geometry.size_xyz)
    return index_xyz_to_native_physical_mm(index, spacing_xyz_mm=geometry.spacing_xyz_mm)


def load_case(case: str, archives: Path) -> dict[str, Any]:
    """Loader in the shape ``open_lung_run_case.prepare_case`` expects."""
    archive_sha = verify_archive(archives, case)
    spec = decode_spec(case)
    geometry = case_geometry(spec.case_id)
    path = archive_path(archives, case)
    files = {path.name: archive_sha}
    with ZipFile(path) as archive:
        members = landmark_members(archive.namelist())
        images = {
            phase: to_image(read_phase(archive, phase=phase, spec=spec), geometry.spacing_xyz_mm)
            for phase in (FIXED_PHASE, MOVING_PHASE)
        }
        points = {}
        for phase, name in members.items():
            payload = archive.read(name)
            files[name] = hashlib.sha256(payload).hexdigest()
            points[phase] = rows_to_mm(parse_landmarks(payload.decode("utf-8")), case)
    return {
        "fixed": images[FIXED_PHASE],
        "moving": images[MOVING_PHASE],
        "fixed_points": {"primary": points[FIXED_PHASE]},
        "moving_points": {"primary": points[MOVING_PHASE]},
        "prealignment": "geometric_centre_translation",
        "source_frames": {
            "fixed_phase": FIXED_PHASE,
            "moving_phase": MOVING_PHASE,
            "frame": "origin zero, identity direction, +x RL, +y AP, +z SI (raw order)",
        },
        "files_sha256": files,
    }
