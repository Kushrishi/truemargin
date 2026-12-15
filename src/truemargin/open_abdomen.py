"""Open abdomen and liver CT landmark cohorts (Abdominal-DIR-QA, Liver-DIR-QA).

The protocol is ``docs/abdomen_liver_elastix_protocol.md``. This module holds
only the frozen choices that do not need image data: where each archive is,
which archive members form a case, how landmark rows become voxel indices, and
the geometry rule that puts both images of a case in an identity-direction
frame.

Readings:

* Abdominal-DIR-QA (cohort ``abd``): rows are zero-based ``(i, j, k)`` NIfTI
  indices. The format preflight (``scripts/abdomen_liver_preflight.py``) found
  the highest image intensity under this reading on every file it checked.
* Liver-DIR-QA (cohort ``liv``): the preflight could not tell the convention
  from the data. The primary reading is zero-based; the one-based and
  one-based-slice readings are pre-registered sensitivity readings and are
  reported next to it.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

import numpy as np

ZENODO = "https://zenodo.org/api/records/{record}/files/{name}/content"
ARCHIVES = {
    "abd": {
        "record": "14362785",
        "file": "nifti_format.zip",
        "prefix": "nifti_format/",
        "image": "case{n}_img{k}.nii.gz",
        "landmarks": "case{n}_landmarks{k}.txt",
        "dataset": "Abdominal-DIR-QA",
    },
    "liv": {
        "record": "13738577",
        "file": "Dataset.zip",
        "prefix": "Dataset/",
        "image": "case{n}_img{k}.nii",
        "landmarks": "case{n}_landmarks{k}.txt",
        "dataset": "Liver-DIR-QA",
    },
}
COHORTS = tuple(ARCHIVES)
IDENTITY = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)

READINGS = {
    "abd": {"primary": np.zeros(3)},
    "liv": {
        "primary": np.zeros(3),
        "sensitivity_one_based": np.ones(3),
        "sensitivity_z_one_based": np.array([0.0, 0.0, 1.0]),
    },
}

_CASE = re.compile(r"case(\d+)")


def url(cohort: str) -> str:
    archive = ARCHIVES[cohort]
    return ZENODO.format(record=archive["record"], name=archive["file"])


def member(cohort: str, kind: str, number: int, k: int) -> str:
    archive = ARCHIVES[cohort]
    return archive["prefix"] + archive[kind].format(n=number, k=k)


def cases_from_listing(cohort: str, names: Iterable[str]) -> list[str]:
    """Frozen case rule: every case number whose two images and two landmark
    files are all in the archive, in numeric order. Flagged landmark files are
    not used."""
    present = set(names)
    numbers = set()
    for name in present:
        found = _CASE.search(name.rsplit("/", 1)[-1])
        if found:
            numbers.add(int(found.group(1)))
    complete = [
        n
        for n in sorted(numbers)
        if all(
            member(cohort, kind, n, k) in present for kind in ("image", "landmarks") for k in (1, 2)
        )
    ]
    return [f"case{n}" for n in complete]


def case_number(case: str) -> int:
    found = _CASE.fullmatch(case)
    if not found:
        raise ValueError(f"not a case id: {case!r}")
    return int(found.group(1))


def read_rows(text: str) -> tuple[np.ndarray, int]:
    """Numeric landmark rows and the number of non-numeric lines skipped (a
    header line, for example). Rows of unequal width are rejected."""
    rows: list[list[float]] = []
    skipped = 0
    for raw in text.splitlines():
        fields = raw.replace(",", " ").replace("\t", " ").split()
        if not fields:
            continue
        try:
            rows.append([float(f) for f in fields])
        except ValueError:
            skipped += 1
    if not rows:
        raise ValueError("no landmark rows found")
    if len({len(r) for r in rows}) != 1:
        raise ValueError("inconsistent landmark row widths")
    array = np.asarray(rows, dtype=np.float64)
    if not np.isfinite(array).all():
        raise ValueError("landmark rows must be finite")
    return array, skipped


def rows_to_index(rows: np.ndarray, shift: np.ndarray) -> np.ndarray:
    """First three columns of each landmark row, minus the reading's offset."""
    array = np.asarray(rows, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] < 3:
        raise ValueError("landmark rows need at least three columns")
    return array[:, :3] - np.asarray(shift, dtype=np.float64)


def identity_frame(image) -> dict:
    """Put an image in an identity-direction frame with origin zero, in place.

    Both images of a case get the same treatment, so voxel spacing is kept and
    landmark distances in millimetres do not change. The source direction and
    origin are returned for the record.
    """
    source = {
        "direction": [float(v) for v in image.GetDirection()],
        "origin": [float(v) for v in image.GetOrigin()],
    }
    image.SetDirection(IDENTITY)
    image.SetOrigin((0.0, 0.0, 0.0))
    return source
