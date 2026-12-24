"""Geometry for the pancreatic CT/CBCT contour-miss test.

Frozen protocol: docs/pancreas_contour_protocol.md (Amendment 1 records the licence).
This module holds the parts that run before any registration:

* rasterising RTSTRUCT contours onto an image's own voxel grid, using the full
  direction cosines (some original-format CBCTs have tilted slices);
* surface points of a mask and nearest-surface distances;
* the inter-observer threshold T of protocol section 5, computed in the fixed
  T-region (at least 5 mm inside the ROI edge and more than 5 mm from the other
  organ), with target surfaces trimmed by 2 mm at the ROI edge and at the other
  organ;
* the scored area used by the feasibility gate (section 4).

Surfaces are approximated by boundary voxels of the rasterised masks on the
image grid; distances come from Euclidean distance transforms with the voxel
spacing, so they are exact for that voxel surface and within about half a voxel
of the drawn contour. DICOM reading lives in ``read_rtstruct`` and
``read_image_geometry`` and imports pydicom lazily, so the geometry is testable
without it.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from matplotlib.path import Path as MplPath
from scipy import ndimage

T_REGION_INSET_MM = 5.0
T_REGION_OTHER_ORGAN_MM = 5.0
TRIM_MM = 2.0
T_FLOOR_MM = 5.0
PERCENTILE = 95.0


@dataclass(frozen=True)
class Geometry:
    """Voxel grid in DICOM patient coordinates.

    ``origin`` is the centre of voxel (0, 0, 0). ``direction`` has the unit
    vectors of the column (i), row (j) and slice (k) axes as its columns.
    ``spacing`` is (i, j, k) in mm. ``shape`` is (k, j, i), the numpy order.
    """

    origin: np.ndarray
    direction: np.ndarray
    spacing: np.ndarray
    shape: tuple[int, int, int]

    def to_index(self, points: np.ndarray) -> np.ndarray:
        """Patient coordinates (n, 3) to continuous (i, j, k) indices."""
        rel = np.asarray(points, float) - self.origin
        return (rel @ self.direction) / self.spacing

    def to_patient(self, index: np.ndarray) -> np.ndarray:
        """Continuous (i, j, k) indices (n, 3) to patient coordinates."""
        return self.origin + (np.asarray(index, float) * self.spacing) @ self.direction.T

    @property
    def sampling(self) -> tuple[float, float, float]:
        """Spacing in numpy (k, j, i) order for distance transforms."""
        return (float(self.spacing[2]), float(self.spacing[1]), float(self.spacing[0]))


def rasterise(polygons: Iterable[np.ndarray], geom: Geometry, tol: float = 0.25) -> np.ndarray:
    """Fill closed planar contours (each (n, 3) in patient mm) into a boolean mask.

    Each contour must lie in one image slice: its k index must be within ``tol``
    voxels of an integer, otherwise it raises (that would mean the contour plane
    and the slice plane disagree, e.g. tilt handled wrongly). Contours on the same
    slice are combined by XOR, as RTSTRUCT holes are encoded that way.
    """
    mask = np.zeros(geom.shape, bool)
    nk, nj, ni = geom.shape
    jj, ii = np.mgrid[0:nj, 0:ni]
    pix = np.column_stack([ii.ravel(), jj.ravel()]).astype(float)
    for poly in polygons:
        idx = geom.to_index(np.asarray(poly, float).reshape(-1, 3))
        k = idx[:, 2]
        k0 = int(round(float(np.median(k))))
        if np.max(np.abs(k - k0)) > tol:
            raise ValueError(f"contour not in one slice (k spread {np.ptp(k):.2f})")
        if not 0 <= k0 < nk:
            continue
        inside = MplPath(idx[:, :2]).contains_points(pix, radius=1e-9)
        mask[k0] ^= inside.reshape(nj, ni)
    return mask


def boundary(mask: np.ndarray) -> np.ndarray:
    """Boundary voxels: in the mask with a 6-neighbour outside it."""
    if not mask.any():
        return np.zeros_like(mask)
    eroded = ndimage.binary_erosion(mask, structure=ndimage.generate_binary_structure(3, 1))
    return mask & ~eroded


def distance_to(mask: np.ndarray, sampling: Sequence[float]) -> np.ndarray:
    """Distance in mm from every voxel to the nearest voxel of ``mask``."""
    if not mask.any():
        return np.full(mask.shape, np.inf)
    return ndimage.distance_transform_edt(~mask, sampling=sampling)


def depth_inside(mask: np.ndarray, sampling: Sequence[float]) -> np.ndarray:
    """Distance in mm from voxels inside ``mask`` to the nearest voxel outside it
    (zero outside). Used for "at least x mm inside the ROI"."""
    return ndimage.distance_transform_edt(mask, sampling=sampling)


def observer_distances(
    obs_a: np.ndarray,
    obs_b: np.ndarray,
    other_organ: np.ndarray,
    roi: np.ndarray,
    sampling: Sequence[float],
) -> np.ndarray:
    """Symmetrised nearest-surface distances (mm) between two observers' masks of
    one organ, in the T-region of protocol section 5.

    Scored points: boundary voxels of either observer at least 5 mm inside the
    ROI and more than 5 mm from ``other_organ`` (union of both observers'
    contours of the other organ). Target surfaces: the other observer's boundary
    minus voxels within 2 mm of the ROI edge (or outside it) and within 2 mm of
    the other organ. Returns distances from A to B followed by B to A.
    """
    depth = depth_inside(roi, sampling)
    d_other = distance_to(other_organ, sampling)
    scored = (depth >= T_REGION_INSET_MM) & (d_other > T_REGION_OTHER_ORGAN_MM)
    keep = (depth >= TRIM_MM) & (d_other >= TRIM_MM)
    out = []
    for src, dst in ((obs_a, obs_b), (obs_b, obs_a)):
        target = boundary(dst) & keep
        if not target.any():
            continue
        d = distance_to(target, sampling)
        out.append(d[boundary(src) & scored])
    return np.concatenate(out) if out else np.zeros(0)


@dataclass(frozen=True)
class PatientT:
    patient: str
    organ: str
    n_points: int
    p95_mm: float


def patient_percentile(distances: np.ndarray) -> float:
    if distances.size == 0:
        return float("nan")
    return float(np.percentile(distances, PERCENTILE))


def threshold(per_patient: Sequence[PatientT]) -> dict[str, dict[str, float | int]]:
    """T per organ = max(equal-weight mean of patient 95th percentiles, 5 mm).
    Patients with no scored point are left out and counted."""
    result: dict[str, dict[str, float | int]] = {}
    for organ in sorted({p.organ for p in per_patient}):
        vals = [p.p95_mm for p in per_patient if p.organ == organ and np.isfinite(p.p95_mm)]
        missing = sum(1 for p in per_patient if p.organ == organ and not np.isfinite(p.p95_mm))
        mean = float(np.mean(vals)) if vals else float("nan")
        result[organ] = {
            "patients_used": len(vals),
            "patients_without_points": missing,
            "mean_p95_mm": mean,
            "T_mm": max(mean, T_FLOOR_MM) if vals else float("nan"),
        }
    return result


def scored_area_mm2(
    organ: np.ndarray,
    other_organ: np.ndarray,
    roi: np.ndarray,
    t_mm: float,
    sampling: Sequence[float],
    fov: np.ndarray | None = None,
) -> float:
    """Approximate area (mm2) of an organ surface inside the section 3 scored
    region: at least T + 2 mm inside the VOI, more than T + 2 mm from the other
    organ, inside the reconstruction (``fov``). Area per boundary voxel is taken
    as the voxel face area normal to k (in-plane spacing product); this is a
    coarse count for the feasibility gate, not a metric."""
    depth = depth_inside(roi, sampling)
    d_other = distance_to(other_organ, sampling)
    region = (depth >= t_mm + TRIM_MM) & (d_other > t_mm + TRIM_MM)
    if fov is not None:
        region &= fov
    n = int((boundary(organ) & region).sum())
    sk, sj, si = sampling
    face = (sj * si + sk * si + sk * sj) / 3.0
    return n * face


# ---------------------------------------------------------------- DICOM reading


def read_image_geometry(folder: Path) -> Geometry:
    """Geometry of a DICOM image series (one folder), sorted along the slice
    normal. Requires pydicom."""
    import pydicom  # noqa: PLC0415

    ds = [pydicom.dcmread(p, stop_before_pixels=True) for p in sorted(Path(folder).glob("*.dcm"))]
    if not ds:
        raise FileNotFoundError(folder)
    iop = np.array(ds[0].ImageOrientationPatient, float)
    row, col = iop[:3], iop[3:]
    normal = np.cross(row, col)
    ds.sort(key=lambda d: float(np.dot(np.array(d.ImagePositionPatient, float), normal)))
    pos = np.array([d.ImagePositionPatient for d in ds], float)
    steps = np.diff(pos @ normal)
    if len(steps) and np.ptp(steps) > 1e-3:
        raise ValueError(f"uneven slice spacing in {folder}")
    dk = float(steps[0]) if len(steps) else float(getattr(ds[0], "SliceThickness", 1.0))
    ps = np.array(ds[0].PixelSpacing, float)  # (row spacing, column spacing)
    direction = np.column_stack([row, col, normal])
    return Geometry(
        origin=pos[0],
        direction=direction,
        spacing=np.array([ps[1], ps[0], dk]),
        shape=(len(ds), int(ds[0].Rows), int(ds[0].Columns)),
    )


def read_image_array(folder: Path) -> np.ndarray:
    """Stored values (rescaled to HU) of a DICOM series as a (k, j, i) array, in
    the same slice order as ``read_image_geometry``. Requires pydicom."""
    import pydicom  # noqa: PLC0415

    ds = [pydicom.dcmread(p) for p in sorted(Path(folder).glob("*.dcm"))]
    iop = np.array(ds[0].ImageOrientationPatient, float)
    normal = np.cross(iop[:3], iop[3:])
    ds.sort(key=lambda d: float(np.dot(np.array(d.ImagePositionPatient, float), normal)))
    return np.stack(
        [
            d.pixel_array.astype(np.float32) * float(getattr(d, "RescaleSlope", 1))
            + float(getattr(d, "RescaleIntercept", 0))
            for d in ds
        ]
    )


def reconstruction_mask(image: np.ndarray) -> tuple[np.ndarray, float]:
    """Voxels inside the CBCT reconstruction of a resampled CBCT.

    Padding outside the reconstruction is taken as voxels holding exactly the
    image minimum that are connected (6-neighbour) to the volume border. Returns
    the mask and the padding fraction; with no such padding every voxel counts.
    """
    pad = image == image.min()
    labels, _ = ndimage.label(pad)
    border = np.unique(
        np.concatenate(
            [labels[[0, -1]].ravel(), labels[:, [0, -1]].ravel(), labels[:, :, [0, -1]].ravel()]
        )
    )
    border = border[border > 0]
    padding = np.isin(labels, border)
    return ~padding, float(padding.mean())


def read_rtstruct(path: Path) -> dict[str, list[np.ndarray]]:
    """ROI name -> list of (n, 3) closed planar contours in patient mm."""
    import pydicom  # noqa: PLC0415

    ds = pydicom.dcmread(path)
    names = {r.ROINumber: r.ROIName for r in ds.StructureSetROISequence}
    out: dict[str, list[np.ndarray]] = {}
    for roi in ds.ROIContourSequence:
        polys = []
        for c in getattr(roi, "ContourSequence", []):
            if getattr(c, "ContourGeometricType", "CLOSED_PLANAR") != "CLOSED_PLANAR":
                continue
            polys.append(np.array(c.ContourData, float).reshape(-1, 3))
        out[names[roi.ReferencedROINumber]] = polys
    return out
