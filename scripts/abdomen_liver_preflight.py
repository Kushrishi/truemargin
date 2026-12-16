"""Format preflight for the open abdomen and liver CT landmark datasets.

Usage::

    python scripts/abdomen_liver_preflight.py --out preflight/

This reads file layouts, image headers and landmark coordinates only. It does
not register any image and does not compute any landmark error, so nothing it
prints can steer a later choice towards a better outcome. Its report fixes the
facts a study protocol needs before it is frozen:

* the member names inside each Zenodo archive and how cases are named;
* for one Abdominal-DIR-QA case, how the MATLAB arrays and landmark rows relate
  to the NIfTI voxel arrays and ``.txt`` landmark rows (exact array checks);
* for a few cases per dataset, the mean image intensity at the landmarks under
  each candidate index reading. Landmarks sit on contrast-filled vessel
  bifurcations, which are brighter than the surrounding tissue, so a wrong
  reading shows up as a darker mean. This is a check on the reading, not on any
  registration.

The datasets (CC BY 4.0) are Criscuolo et al., Abdominal-DIR-QA (Zenodo record
14362785) and Liver-DIR-QA (Zenodo record 13738577), from Deshan Yang's group,
the same group as Lung-DIR-QA.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import itertools
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

ZENODO = "https://zenodo.org/api/records/{record}/files/{name}/content"
ARCHIVES = {
    "abdomen_nifti": ("14362785", "nifti_format.zip"),
    "abdomen_matlab": ("14362785", "matlab_format.zip"),
    "liver": ("13738577", "Dataset.zip"),
}
INTENSITY_CASES = {"abdomen_nifti": (1, 2, 21), "liver": (1, 2, 4)}


def _url(key: str) -> str:
    record, name = ARCHIVES[key]
    return ZENODO.format(record=record, name=name)


def _retry(action: Any, attempts: int = 6) -> Any:
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            return action()
        except Exception as exc:  # pragma: no cover - network
            last = exc
            time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"remote zip access failed: {last}")


def list_members(key: str) -> list[dict[str, Any]]:
    from remotezip import RemoteZip

    def read() -> list[dict[str, Any]]:
        with RemoteZip(_url(key)) as archive:
            return [
                {"name": info.filename, "size": info.file_size, "packed": info.compress_size}
                for info in archive.infolist()
            ]

    return _retry(read)


def read_member(key: str, name: str) -> bytes:
    from remotezip import RemoteZip

    def read() -> bytes:
        with RemoteZip(_url(key)) as archive:
            return archive.read(name)

    return _retry(read)


def case_number(name: str) -> int | None:
    """Case number in a member name such as ``case_07/...`` or ``Case7_img1.nii``."""
    match = re.search(r"(?i)case[ _-]?0*(\d+)", name)
    return int(match.group(1)) if match else None


def case_members(members: list[dict[str, Any]], number: int) -> list[str]:
    return [
        m["name"]
        for m in members
        if not m["name"].endswith("/") and case_number(m["name"]) == number
    ]


def _image(data: bytes, name: str, workdir: Path) -> Any:
    import SimpleITK as sitk

    suffix = ".nii.gz" if name.endswith(".gz") else Path(name).suffix
    path = workdir / f"member{suffix}"
    path.write_bytes(data)
    return sitk.ReadImage(str(path), sitk.sitkFloat32)


def _rows(data: bytes) -> np.ndarray:
    rows = []
    for line in data.decode("utf-8", errors="replace").splitlines():
        fields = line.replace(",", " ").replace("\t", " ").split()
        if fields:
            try:
                rows.append([float(f) for f in fields])
            except ValueError:
                continue
    return np.asarray(rows, dtype=np.float64)


def array_relation(mat: np.ndarray, nii_xyz: np.ndarray) -> list[dict[str, Any]]:
    """Axis permutations and flips under which a MATLAB array equals a NIfTI array.

    ``nii_xyz`` is indexed (i, j, k) like the NIfTI file. A match ``(perm, flips)``
    means ``mat == nii_xyz.transpose(perm) - offset`` after flipping the listed MATLAB
    axes, for one constant intensity offset (the archives store HU shifted by
    different constants).
    """
    matches = []
    for perm in itertools.permutations(range(3)):
        moved = np.transpose(nii_xyz, perm)
        if moved.shape != mat.shape:
            continue
        for flips in itertools.product((False, True), repeat=3):
            candidate = moved
            for axis, flip in enumerate(flips):
                if flip:
                    candidate = np.flip(candidate, axis=axis)
            gap = candidate - mat
            offset = float(np.median(gap))
            difference = float(np.max(np.abs(gap - offset)))
            if difference < 1e-3:
                matches.append(
                    {
                        "perm": list(perm),
                        "flips": list(flips),
                        "max_abs": difference,
                        "intensity_offset": offset,
                    }
                )
    return matches


def best_correlation(mat: np.ndarray, nii_xyz: np.ndarray) -> dict[str, Any] | None:
    """Axis permutation and flips with the highest intensity correlation.

    Used where no exact relation exists, for example when one archive stores
    clipped or rescaled intensities. Returns None if no shape matches.
    """
    best: dict[str, Any] | None = None
    for perm in itertools.permutations(range(3)):
        moved = np.transpose(nii_xyz, perm)
        if moved.shape != mat.shape:
            continue
        for flips in itertools.product((False, True), repeat=3):
            candidate = moved
            for axis, flip in enumerate(flips):
                if flip:
                    candidate = np.flip(candidate, axis=axis)
            r = float(np.corrcoef(candidate[::2, ::2, :].ravel(), mat[::2, ::2, :].ravel())[0, 1])
            if best is None or r > best["correlation"]:
                best = {"perm": list(perm), "flips": list(flips), "correlation": round(r, 5)}
    return best


def row_relation(
    mat_rows: np.ndarray, txt_rows: np.ndarray, mat_shape: tuple[int, ...], match: dict[str, Any]
) -> dict[str, Any]:
    """Offsets between ``.txt`` rows and MATLAB rows mapped into NIfTI index order.

    With the array relation ``mat = flip(transpose(nii, perm))``, a MATLAB
    one-based position ``m`` on axis ``a`` is the NIfTI zero-based position
    ``m - 1`` on axis ``perm[a]``, or ``size - m`` if that axis is flipped. The
    report gives ``txt - expected`` per NIfTI column: zeros mean the ``.txt``
    rows are zero-based NIfTI indices.
    """
    expected = np.zeros_like(mat_rows)
    for axis in range(3):
        target = match["perm"][axis]
        values = mat_rows[:, axis]
        expected[:, target] = mat_shape[axis] - values if match["flips"][axis] else values - 1.0
    difference = txt_rows[:, :3] - expected
    return {
        "median_offset_xyz": np.median(difference, axis=0).round(4).tolist(),
        "max_spread_xyz": np.ptp(difference, axis=0).round(4).tolist(),
    }


READINGS = {
    "txt_as_zero_based": np.array([0.0, 0.0, 0.0]),
    "txt_one_based": np.array([1.0, 1.0, 1.0]),
    "txt_z_one_based": np.array([0.0, 0.0, 1.0]),
}


def intensity_at(image: Any, rows: np.ndarray) -> dict[str, float]:
    """Mean intensity at landmark rows under each candidate index reading."""
    import SimpleITK as sitk
    from scipy.ndimage import map_coordinates

    array_zyx = sitk.GetArrayFromImage(image).astype(np.float64)
    out = {}
    for name, shift in READINGS.items():
        index_xyz = rows[:, :3] - shift
        out[name] = round(
            float(map_coordinates(array_zyx, index_xyz[:, ::-1].T, order=1, mode="nearest").mean()),
            2,
        )
    out["image_median"] = round(float(np.median(array_zyx)), 2)
    out["image_p95"] = round(float(np.quantile(array_zyx, 0.95)), 2)
    return out


def _geometry(image: Any) -> dict[str, Any]:
    return {
        "size_xyz": list(image.GetSize()),
        "spacing_xyz": [round(v, 6) for v in image.GetSpacing()],
        "origin_xyz": [round(v, 4) for v in image.GetOrigin()],
        "direction": [round(v, 6) for v in image.GetDirection()],
    }


def describe_case(key: str, names: list[str], workdir: Path) -> dict[str, Any]:
    """Headers, landmark row shapes and intensity checks for one case."""
    import SimpleITK as sitk

    report: dict[str, Any] = {"members": names, "images": {}, "landmarks": {}}
    images: dict[str, Any] = {}
    rows: dict[str, np.ndarray] = {}
    for name in names:
        lower = name.lower()
        if lower.endswith((".nii", ".nii.gz", ".mha", ".mhd")):
            data = read_member(key, name)
            image = _image(data, name, workdir)
            images[name] = image
            report["images"][name] = dict(
                _geometry(image),
                sha256=hashlib.sha256(data).hexdigest(),
                min=float(sitk.GetArrayViewFromImage(image).min()),
            )
        elif lower.endswith(".txt"):
            data = read_member(key, name)
            rows[name] = _rows(data)
            report["landmarks"][name] = {
                "rows": int(rows[name].shape[0]),
                "width": int(rows[name].shape[1]) if rows[name].size else 0,
                "min": rows[name].min(axis=0).round(3).tolist() if rows[name].size else None,
                "max": rows[name].max(axis=0).round(3).tolist() if rows[name].size else None,
                "integer_share": float(np.mean(np.isclose(rows[name], np.round(rows[name])))),
            }
    pairs = pair_files(list(images), list(rows))
    report["pairs"] = pairs
    report["intensity"] = {
        txt: intensity_at(images[img], rows[txt]) for img, txt in pairs if rows[txt].size
    }
    return report


def pair_files(images: list[str], texts: list[str]) -> list[tuple[str, str]]:
    """Match each landmark file to the image with the same trailing number."""

    def tag(name: str) -> str | None:
        stem = Path(name).name.lower().replace(".nii.gz", "").rsplit(".", 1)[0]
        stem = re.sub(r"(?i)case[ _-]?\d+", "", stem)
        found = re.findall(r"\d+", stem)
        return found[-1] if found else None

    by_tag = {tag(n): n for n in images}
    return [(by_tag[tag(t)], t) for t in texts if tag(t) in by_tag]


def matlab_check(members: list[dict[str, Any]], number: int, workdir: Path) -> dict[str, Any]:
    """Compare one MATLAB case file with the NIfTI files of the same case."""
    import SimpleITK as sitk
    from scipy.io import loadmat

    mat_names = [n for n in case_members(members, number) if n.lower().endswith(".mat")]
    if not mat_names:
        return {"status": "no_mat_member"}
    data = read_member("abdomen_matlab", mat_names[0])
    try:
        content = loadmat(io.BytesIO(data))
    except NotImplementedError:
        import h5py

        handle = h5py.File(io.BytesIO(data), "r")
        content = {k: np.asarray(handle[k]).T for k in handle.keys()}
    arrays = {
        k: np.asarray(v)
        for k, v in content.items()
        if not k.startswith("__") and isinstance(v, np.ndarray)
    }
    report: dict[str, Any] = {
        "mat_member": mat_names[0],
        "variables": {k: list(v.shape) for k, v in arrays.items()},
    }
    nifti_members = list_members("abdomen_nifti")
    names = case_members(nifti_members, number)
    images = {
        n: _image(read_member("abdomen_nifti", n), n, workdir)
        for n in names
        if n.lower().endswith((".nii", ".nii.gz"))
    }
    texts = {n: _rows(read_member("abdomen_nifti", n)) for n in names if n.lower().endswith(".txt")}
    relations = []
    for var, array in arrays.items():
        if array.ndim != 3:
            continue
        for name, image in images.items():
            nii_xyz = np.transpose(sitk.GetArrayFromImage(image), (2, 1, 0)).astype(np.float64)
            found = array_relation(array.astype(np.float64), nii_xyz)
            if not found:
                best = best_correlation(array.astype(np.float64), nii_xyz)
                found = [best] if best is not None and best["correlation"] > 0.99 else []
            for match in found:
                entry = {"mat_var": var, "nifti": name, **match, "rows": {}}
                for lm_var, lm in arrays.items():
                    if lm.ndim != 2 or lm.shape[1] != 3:
                        continue
                    for txt_name, txt in texts.items():
                        if txt.shape[0] == lm.shape[0]:
                            entry["rows"][f"{lm_var}~{txt_name}"] = row_relation(
                                lm.astype(np.float64), txt, array.shape, match
                            )
                relations.append(entry)
    report["relations"] = relations
    return report


# Abdominal-DIR-QA and Liver-DIR-QA cases that share an image pair (Abdominal-DIR-QA
# README). Both datasets marked vessel bifurcations, so some points are the same
# anatomy. Matching the two landmark sets in one index space tells which liver
# reading is right without any registration.
OVERLAP = ((1, 4), (3, 5), (4, 6), (5, 7), (6, 8))
LIVER_READINGS = {
    "zero_based": np.array([0.0, 0.0, 0.0]),
    "one_based": np.array([1.0, 1.0, 1.0]),
    "z_one_based": np.array([0.0, 0.0, 1.0]),
}


def nearest_summary(points_mm: np.ndarray, reference_mm: np.ndarray) -> dict[str, Any]:
    """Nearest-neighbour distances from each point to a reference set (mm)."""
    from scipy.spatial import cKDTree

    distance, _ = cKDTree(reference_mm).query(points_mm)
    return {
        "median_mm": round(float(np.median(distance)), 3),
        "within_1mm": int(np.sum(distance <= 1.0)),
        "within_2mm": int(np.sum(distance <= 2.0)),
        "points": int(len(distance)),
    }


def overlap_check(workdir: Path) -> dict[str, Any]:
    """Liver landmark reading from the image pairs both datasets share."""
    import SimpleITK as sitk

    report: dict[str, Any] = {}
    for abdomen, liver in OVERLAP:
        entry: dict[str, Any] = {}
        a_img = _image(
            read_member("abdomen_nifti", f"nifti_format/case{abdomen}_img1.nii.gz"),
            "a.nii.gz",
            workdir,
        )
        l_img = _image(read_member("liver", f"Dataset/case{liver}_img1.nii"), "l.nii", workdir)
        a_xyz = np.transpose(sitk.GetArrayFromImage(a_img), (2, 1, 0)).astype(np.float64)
        l_xyz = np.transpose(sitk.GetArrayFromImage(l_img), (2, 1, 0)).astype(np.float64)
        matches = array_relation(l_xyz, a_xyz)
        entry["array_relation"] = matches
        if not matches:
            best = best_correlation(l_xyz, a_xyz)
            entry["best_correlation"] = best
            if best is not None and best["correlation"] > 0.99:
                matches = [best]
        a_rows = _rows(read_member("abdomen_nifti", f"nifti_format/case{abdomen}_landmarks1.txt"))
        l_rows = _rows(read_member("liver", f"Dataset/case{liver}_landmarks1.txt"))
        spacing = np.asarray(a_img.GetSpacing(), dtype=np.float64)
        a_mm = a_rows[:, :3] * spacing
        if len(matches) == 1 and matches[0]["perm"] == [0, 1, 2]:
            flips = matches[0]["flips"]
            size = np.asarray(a_xyz.shape, dtype=np.float64)
            for name, shift in LIVER_READINGS.items():
                index = l_rows[:, :3] - shift
                for axis, flip in enumerate(flips):
                    if flip:
                        index[:, axis] = size[axis] - 1.0 - index[:, axis]
                entry[name] = nearest_summary(index * spacing, a_mm)
        else:
            entry["status"] = "no_unique_axis_aligned_relation"
        report[f"abdomen{abdomen}_liver{liver}"] = entry
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, default=Path("preflight_work"))
    parser.add_argument(
        "--overlap-only", action="store_true", help="only the shared-image liver reading check"
    )
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    args.workdir.mkdir(parents=True, exist_ok=True)
    if args.overlap_only:
        report = {"overlap": overlap_check(args.workdir)}
        try:
            report["matlab_case1"] = matlab_check(list_members("abdomen_matlab"), 1, args.workdir)
        except Exception as exc:
            report["matlab_case1"] = {"error": repr(exc)}
        (args.out / "overlap.json").write_text(json.dumps(report, indent=2) + "\n")
        print(json.dumps(report, indent=2))
        return 0
    report: dict[str, Any] = {"archives": {k: _url(k) for k in ARCHIVES}, "listing": {}}
    listings = {key: list_members(key) for key in ARCHIVES}
    for key, members in listings.items():
        numbers = sorted({n for n in (case_number(m["name"]) for m in members) if n is not None})
        report["listing"][key] = {
            "members": len(members),
            "bytes": int(sum(m["size"] for m in members)),
            "case_numbers": numbers,
            "first_members": [m["name"] for m in members[:60]],
        }
        (args.out / f"{key}_members.json").write_text(json.dumps(members, indent=1) + "\n")
    report["cases"] = {}
    for key, numbers in INTENSITY_CASES.items():
        for number in numbers:
            names = case_members(listings[key], number)
            try:
                report["cases"][f"{key}:{number}"] = describe_case(key, names, args.workdir)
            except Exception as exc:  # recorded so the listing still arrives
                report["cases"][f"{key}:{number}"] = {"members": names, "error": repr(exc)}
    try:
        report["matlab_case1"] = matlab_check(listings["abdomen_matlab"], 1, args.workdir)
    except Exception as exc:
        report["matlab_case1"] = {"error": repr(exc)}
    (args.out / "preflight.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
