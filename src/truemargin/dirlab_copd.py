"""DIR-Lab COPDgene loader for the combined-ranker test (``docs/combined_ranker_protocol.md``).

The ten packets stay on a private machine. This module checks their hashes,
finds the two breath-hold images and the two 300-landmark files by name, reads
the images with the DIR-Lab 4DCT convention qualified for this repository
(little-endian int16, x fastest, no reordering or rescaling) and maps landmark
rows to millimetres with the same rule (xyz - 1, then spacing). Exhale is
fixed and inhale is moving, as T50 fixed and T00 moving for 4DCT. Case
records written from it carry per-landmark values only, never coordinates.

Image dimensions and spacing are the published values (Emory DIR-Lab COPDgene
page; Castillo et al. 2013, doi 10.1088/0031-9155/58/9/2861). A member whose
byte count does not match them is an error, raised before it is decoded, and
the case is reported as excluded rather than read another way.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any
from zipfile import ZipFile

import numpy as np

from truemargin.dirlab import (
    index_xyz_to_native_physical_mm,
    one_based_rl_ap_si_to_zero_based_index_xyz,
)

COHORT = "copd"
CASES = tuple(f"copd{n}" for n in range(1, 11))
FIXED, MOVING = "eBH", "iBH"
LANDMARKS = 300

# Received 2026-12-16 from the password-gated DIR-Lab links; hashed on the
# private machine before any member was opened.
ARCHIVE_BYTES = {
    "copd1": 62498175,
    "copd2": 56019463,
    "copd3": 65613336,
    "copd4": 63748300,
    "copd5": 70100268,
    "copd6": 59075529,
    "copd7": 57861957,
    "copd8": 59107812,
    "copd9": 58876756,
    "copd10": 75513777,
}
ARCHIVE_SHA256 = {
    "copd1": "6f82be9534803d378c764683eb42028a48f6328859428c3c8978836722632370",
    "copd2": "7c930297ebb77a30c7e3240846e6cbc22772e9bf17c04639e93f648d9558aab3",
    "copd3": "faf3c28cfe4bb8d4b47ddf98a1452b6bc2d0b548455c2a5542685f5eedcd0cf3",
    "copd4": "e7de222b6b9c67033e6403dfef78ba76b9b1e870c8ca33c1d3ae148cfae709f0",
    "copd5": "954920fbbec649e5262cfa4807aec8f27cf4dbc255951f30c43c89590025c20a",
    "copd6": "32cd099698622493b010a1c13f1395a73f42cc7ab130d93e5cb897b003098567",
    "copd7": "d0fb693f86bf2bb61983a5e85eabb43ba7158a13d2944934c81a3a07c7d317dd",
    "copd8": "13ea63623b148f4c7e9f8cc11688bcc2674b9caa50c784eae972cccccf4431f1",
    "copd9": "4c45cf1a5e9d4b76cf03d305d2e255f397d4968449bf9cb56f942e7064d0d9a6",
    "copd10": "985fd5d4fa8d8dab8837925ace19ad0f881750e1583acfcb70995f00efb2b262",
}
# Published (size x, y, z; spacing x, y, z in mm). COPD2's page also shows a
# stray 256 x 256 x 112 line; 512 x 512 x 102 matches its other fields and is
# the only size accepted.
GEOMETRY: dict[str, tuple[tuple[int, int, int], tuple[float, float, float]]] = {
    "copd1": ((512, 512, 121), (0.625, 0.625, 2.5)),
    "copd2": ((512, 512, 102), (0.645, 0.645, 2.5)),
    "copd3": ((512, 512, 126), (0.652, 0.652, 2.5)),
    "copd4": ((512, 512, 126), (0.590, 0.590, 2.5)),
    "copd5": ((512, 512, 131), (0.647, 0.647, 2.5)),
    "copd6": ((512, 512, 119), (0.633, 0.633, 2.5)),
    "copd7": ((512, 512, 112), (0.625, 0.625, 2.5)),
    "copd8": ((512, 512, 115), (0.586, 0.586, 2.5)),
    "copd9": ((512, 512, 116), (0.664, 0.664, 2.5)),
    "copd10": ((512, 512, 135), (0.742, 0.742, 2.5)),
}

_CASE = re.compile(r"copd(10|[1-9])")


def case_number(case: str) -> int:
    found = _CASE.fullmatch(case)
    if not found:
        raise ValueError(f"not a DIR-Lab COPDgene case id: {case!r}")
    return int(found.group(1))


def archive_path(archives: Path, case: str) -> Path:
    return archives / f"{case}.zip"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_archive(archives: Path, case: str) -> str:
    path = archive_path(archives, case)
    if path.stat().st_size != ARCHIVE_BYTES[case]:
        raise ValueError(f"{path.name}: size does not match the recorded packet")
    got = sha256_file(path)
    if got != ARCHIVE_SHA256[case]:
        raise ValueError(f"{path.name}: SHA-256 {got} does not match the recorded packet")
    return got


def expected_bytes(case: str) -> int:
    (x, y, z), _ = GEOMETRY[case]
    return x * y * z * 2


def _base(name: str) -> str:
    return name.rsplit("/", 1)[-1].lower()


def select_members(case: str, infos: list[tuple[str, int]]) -> dict[str, str]:
    """Pick the two images and two 300-landmark files by name and size only.

    ``infos`` holds (member name, uncompressed size). Images: a base name
    ending in ``.img`` that contains ``ibh`` or ``ebh``; landmarks: a base name
    ending in ``.txt`` that contains ``300`` and ``ibh`` or ``ebh``. Anything
    other than exactly one of each, or an image whose size does not match the
    published geometry, is an error raised before any member is opened.
    """
    out: dict[str, list[str]] = {f"{p}_img": [] for p in (FIXED, MOVING)}
    out.update({f"{p}_txt": [] for p in (FIXED, MOVING)})
    for name, size in infos:
        base = _base(name)
        if base.startswith("._") or "__macosx" in name.lower():
            continue
        for phase in (FIXED, MOVING):
            token = phase.lower()
            if token not in base:
                continue
            if base.endswith(".img"):
                if size != expected_bytes(case):
                    raise ValueError(f"{name}: {size} bytes, expected {expected_bytes(case)}")
                out[f"{phase}_img"].append(name)
            elif base.endswith(".txt") and "300" in base:
                out[f"{phase}_txt"].append(name)
    for key, matches in out.items():
        if len(matches) != 1:
            raise ValueError(f"{case}: expected one {key} member, found {matches}")
    return {key: matches[0] for key, matches in out.items()}


def decode(payload: bytes, case: str) -> np.ndarray:
    """Little-endian int16, x fastest, returned as (z, y, x); no other change."""
    if len(payload) != expected_bytes(case):
        raise ValueError("raw image byte count does not match the published geometry")
    (x, y, z), _ = GEOMETRY[case]
    return np.frombuffer(payload, dtype="<i2").reshape(z, y, x).astype(np.int16, copy=True)


def parse_landmarks(text: str) -> np.ndarray:
    rows = []
    for line in text.splitlines():
        parts = [p for p in re.split(r"[\s,]+", line.strip()) if p]
        if not parts:
            continue
        if len(parts) != 3:
            raise ValueError("landmark row does not have three values")
        rows.append([float(p) for p in parts])
    values = np.asarray(rows, dtype=np.float64)
    if values.shape != (LANDMARKS, 3):
        raise ValueError(f"expected {LANDMARKS} landmark rows, got {values.shape}")
    return values


def rows_to_mm(rows: np.ndarray, case: str) -> np.ndarray:
    size, spacing = GEOMETRY[case]
    index = one_based_rl_ap_si_to_zero_based_index_xyz(rows, size_xyz=size)
    return index_xyz_to_native_physical_mm(index, spacing_xyz_mm=spacing)


def to_image(array_zyx: np.ndarray, spacing_xyz: tuple[float, float, float]) -> Any:
    import SimpleITK as sitk

    image = sitk.GetImageFromArray(np.asarray(array_zyx, dtype=np.float32))
    image.SetSpacing(tuple(float(v) for v in spacing_xyz))
    image.SetOrigin((0.0, 0.0, 0.0))
    return image


def load_case(case: str, archives: Path) -> dict[str, Any]:
    """Loader in the shape ``open_lung_run_case.prepare_case`` expects."""
    archive_sha = verify_archive(archives, case)
    path = archive_path(archives, case)
    files = {path.name: archive_sha}
    _, spacing = GEOMETRY[case]
    with ZipFile(path) as archive:
        members = select_members(case, [(i.filename, i.file_size) for i in archive.infolist()])
        images = {
            phase: to_image(decode(archive.read(members[f"{phase}_img"]), case), spacing)
            for phase in (FIXED, MOVING)
        }
        points = {}
        for phase in (FIXED, MOVING):
            payload = archive.read(members[f"{phase}_txt"])
            files[members[f"{phase}_txt"]] = hashlib.sha256(payload).hexdigest()
            points[phase] = rows_to_mm(parse_landmarks(payload.decode("utf-8")), case)
    return {
        "fixed": images[FIXED],
        "moving": images[MOVING],
        "fixed_points": {"primary": points[FIXED]},
        "moving_points": {"primary": points[MOVING]},
        "prealignment": "geometric_centre_translation",
        "source_frames": {
            "fixed_phase": FIXED,
            "moving_phase": MOVING,
            "frame": "origin zero, identity direction, +x RL, +y AP, +z SI (raw order)",
        },
        "files_sha256": files,
    }
