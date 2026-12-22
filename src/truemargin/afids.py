"""AFIDs round-trip test: fiducial files, file choice and affine prealignment.

The protocol is ``docs/afids_round_trip_protocol.md``. Nothing here downloads
data. Each subject (moving) is registered to the MNI152NLin2009cAsym template
(fixed): a frozen SimpleITK affine first, then the network on the template grid.
Fiducials are read from Slicer ``.fcsv`` files (mean "groundtruth" placements),
turned into ITK's LPS frame from the header's coordinate system, and subject
fiducials are carried into the template frame by the inverse affine.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import numpy as np

COHORTS = {"LHSCPD": "ds004471", "SNSX": "ds004470"}
TEMPLATE = "MNI152NLin2009cAsym"
TEMPLATE_URL = (
    "https://templateflow.s3.amazonaws.com/tpl-MNI152NLin2009cAsym/"
    "tpl-MNI152NLin2009cAsym_res-01_T1w.nii.gz"
)
FIDUCIALS = 32
AFFINE_SEED = 20261222

_SUB = re.compile(r"sub-([A-Za-z0-9]+)")


def read_fcsv(text: str) -> tuple[list[str], np.ndarray]:
    """Fiducial labels and (n, 3) LPS millimetres from one Slicer markups file.

    ``# CoordinateSystem`` of RAS, 0 or missing (Slicer's default) is turned into
    LPS by negating x and y; LPS or 1 is used as is. Columns come from the
    ``# columns`` line when present (x, y, z and label), else Slicer's fixed
    order (id, x, y, z, ..., label at index 11).
    """
    system = "RAS"
    columns: list[str] | None = None
    rows: list[list[str]] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith("#"):
            body = line.lstrip("#").strip()
            key, _, value = body.partition("=")
            key, value = key.strip().lower(), value.strip()
            if key == "coordinatesystem":
                system = {"0": "RAS", "1": "LPS"}.get(value, value.upper())
            elif key == "columns":
                columns = [c.strip().lower() for c in value.split(",")]
            continue
        rows.append([c.strip() for c in line.split(",")])
    if not rows:
        raise ValueError("no fiducial rows")
    if columns is not None and all(c in columns for c in ("x", "y", "z")):
        ix, iy, iz = (columns.index(c) for c in ("x", "y", "z"))
        il = columns.index("label") if "label" in columns else None
    else:
        ix, iy, iz, il = 1, 2, 3, 11
    values = np.asarray([[float(r[ix]), float(r[iy]), float(r[iz])] for r in rows])
    labels = [
        r[il] if il is not None and il < len(r) and r[il] else str(k + 1)
        for k, r in enumerate(rows)
    ]
    if system == "RAS":
        values[:, :2] *= -1.0
    elif system != "LPS":
        raise ValueError(f"unknown coordinate system {system!r}")
    if not np.isfinite(values).all():
        raise ValueError("fiducials must be finite")
    return labels, values


def pair(template: tuple[list[str], np.ndarray], subject: tuple[list[str], np.ndarray]):
    """Pair by label when both files carry the same 32 labels, else by order."""
    tl, tv = template
    sl, sv = subject
    if len(tl) != FIDUCIALS or len(sl) != FIDUCIALS:
        raise ValueError(f"expected {FIDUCIALS} fiducials, got {len(tl)} and {len(sl)}")
    if len(set(tl)) == FIDUCIALS and set(tl) == set(sl):
        return tv, sv[[sl.index(label) for label in tl]]
    return tv, sv


@dataclass(frozen=True)
class Subject:
    cohort: str
    subject: str
    image: str
    fiducials: str


def _subject_id(path: str) -> str | None:
    m = _SUB.search(path)
    return m.group(1) if m else None


def template_fiducials(paths: Iterable[str]) -> str:
    hits = [
        p
        for p in paths
        if p.endswith(".fcsv") and TEMPLATE in p and "groundtruth" in p.lower() and "sub-" not in p
    ]
    if len(hits) != 1:
        raise ValueError(f"need exactly one template groundtruth file, found {len(hits)}")
    return hits[0]


def subjects(
    fiducial_paths: Iterable[str], image_paths: dict[str, Iterable[str]]
) -> tuple[list[Subject], dict[str, str]]:
    """Subjects chosen by file name only; ``image_paths[cohort]`` lists that cohort's files."""
    fid = list(fiducial_paths)
    out: list[Subject] = []
    excluded: dict[str, str] = {}
    for cohort in COHORTS:
        images: dict[str, list[str]] = {}
        for p in image_paths.get(cohort, []):
            sid = _subject_id(p)
            if sid and "/anat/" in p and p.endswith("T1w.nii.gz"):
                images.setdefault(sid, []).append(p)
        fids: dict[str, list[str]] = {}
        for p in fid:
            sid = _subject_id(p)
            if sid and cohort in p and p.endswith(".fcsv") and "groundtruth" in p.lower():
                fids.setdefault(sid, []).append(p)
        for sid in sorted(set(images) | set(fids)):
            key = f"{cohort}:sub-{sid}"
            if len(fids.get(sid, [])) != 1:
                excluded[key] = f"fiducial_files:{len(fids.get(sid, []))}"
                continue
            if not images.get(sid):
                excluded[key] = "no_T1w"
                continue
            out.append(Subject(cohort, f"sub-{sid}", sorted(images[sid])[0], fids[sid][0]))
    return out, excluded


def prealign(fixed: Any, moving: Any) -> Any:
    """Frozen affine (SimpleITK); returns the transform mapping fixed points to moving points."""
    import SimpleITK as sitk

    f = sitk.Cast(fixed, sitk.sitkFloat32)
    m = sitk.Cast(moving, sitk.sitkFloat32)
    initial = sitk.CenteredTransformInitializer(
        f, m, sitk.AffineTransform(3), sitk.CenteredTransformInitializerFilter.MOMENTS
    )
    reg = sitk.ImageRegistrationMethod()
    reg.SetMetricAsMattesMutualInformation(numberOfHistogramBins=50)
    reg.SetMetricSamplingStrategy(reg.RANDOM)
    reg.SetMetricSamplingPercentage(0.10, AFFINE_SEED)
    reg.SetInterpolator(sitk.sitkLinear)
    reg.SetOptimizerAsRegularStepGradientDescent(
        learningRate=1.0, minStep=1e-4, numberOfIterations=200
    )
    reg.SetOptimizerScalesFromPhysicalShift()
    reg.SetShrinkFactorsPerLevel([4, 2, 1])
    reg.SetSmoothingSigmasPerLevel([2, 1, 0])
    reg.SmoothingSigmasAreSpecifiedInPhysicalUnitsOff()
    reg.SetInitialTransform(initial, inPlace=False)
    return reg.Execute(f, m)


def to_template(fixed: Any, moving: Any, transform: Any, moving_lps: np.ndarray):
    """Subject image resampled on the template grid and subject fiducials in template LPS."""
    import SimpleITK as sitk

    resampled = sitk.Resample(moving, fixed, transform, sitk.sitkLinear, 0.0, sitk.sitkFloat32)
    inverse = transform.GetInverse()
    points = np.asarray([inverse.TransformPoint([float(c) for c in p]) for p in moving_lps])
    return resampled, points
