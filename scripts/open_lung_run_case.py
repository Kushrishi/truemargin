"""Run the frozen estimator on one open lung-CT landmark case and score it.

Usage::

    python scripts/open_lung_run_case.py --cohort popi --case bl --out results/open_lung/cases
    python scripts/open_lung_run_case.py --cohort ldq --case case3 --out results/open_lung/cases

The protocol is ``docs/open_lung_landmark_protocol.md``. This script downloads
the two images and two landmark files of one case from the public source, builds
the 2 mm analysis grid, runs the unchanged nine-member estimator forward and in
reverse, and writes one JSON record with per-landmark values (no landmark
coordinates, no image data). Every exclusion is recorded with its reason.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import comparators, dirlab_copd, dirlab_study, lung250, open_abdomen, open_lung
from truemargin import hyperparameter as hyper

POPI_BASE = "https://www.creatis.insa-lyon.fr/~srit/POPI/MedPhys11"
LDQ_URL = "https://zenodo.org/api/records/8200423/files/lung_landmarks.zip/content"
LDQ_PREFIX = "zenodo_zip/images_and_landmarks/nii-txt/"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fetch(url: str, attempts: int = 4) -> bytes:
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            with urllib.request.urlopen(url, timeout=300) as response:  # noqa: S310
                return response.read()
        except Exception as exc:  # pragma: no cover - network
            last = exc
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}: {last}")


def _geometry(image: Any) -> open_lung.Geometry:
    return open_lung.Geometry(
        size_xyz=tuple(int(v) for v in image.GetSize()),  # type: ignore[arg-type]
        spacing_xyz=tuple(float(v) for v in image.GetSpacing()),  # type: ignore[arg-type]
        origin_xyz=tuple(float(v) for v in image.GetOrigin()),  # type: ignore[arg-type]
        direction=tuple(float(v) for v in image.GetDirection()),
    )


def load_popi(case: str, workdir: Path) -> dict[str, Any]:
    import SimpleITK as sitk

    files: dict[str, str] = {}
    for phase in (open_lung.POPI_FIXED_PHASE, open_lung.POPI_MOVING_PHASE):
        for suffix in ("mhd", "raw"):
            data = _fetch(f"{POPI_BASE}/{case}/mhd/{phase}.{suffix}")
            (workdir / f"{phase}.{suffix}").write_bytes(data)
            files[f"{phase}.{suffix}"] = _sha256(data)
    points = {}
    for phase in (open_lung.POPI_FIXED_PHASE, open_lung.POPI_MOVING_PHASE):
        data = _fetch(f"{POPI_BASE}/{case}/pts/{phase}.pts")
        files[f"{phase}.pts"] = _sha256(data)
        points[phase] = open_lung.read_popi_points(data.decode("utf-8"))
    fixed = sitk.ReadImage(str(workdir / f"{open_lung.POPI_FIXED_PHASE}.mhd"), sitk.sitkFloat32)
    moving = sitk.ReadImage(str(workdir / f"{open_lung.POPI_MOVING_PHASE}.mhd"), sitk.sitkFloat32)
    return {
        "fixed": fixed,
        "moving": moving,
        "fixed_points": {"primary": points[open_lung.POPI_FIXED_PHASE]},
        "moving_points": {"primary": points[open_lung.POPI_MOVING_PHASE]},
        "prealignment": "identity",
        "files_sha256": files,
    }


def _ldq_member(name: str, attempts: int = 6) -> bytes:
    """One file of the Lung-DIR-QA archive. If ``TRUEMARGIN_LDQ_CACHE`` names a folder
    holding the file (filled once from the same archive), it is read from there; the
    callers compare every file's SHA-256 with the saved records."""
    cache = os.environ.get("TRUEMARGIN_LDQ_CACHE")
    if cache and (Path(cache) / name).is_file():
        return (Path(cache) / name).read_bytes()
    from remotezip import RemoteZip

    last: Exception | None = None
    for attempt in range(attempts):
        try:
            with RemoteZip(LDQ_URL) as archive:
                return archive.read(f"{LDQ_PREFIX}{name}")
        except Exception as exc:  # pragma: no cover - network
            last = exc
            time.sleep(30 * (attempt + 1))
    raise RuntimeError(f"Lung-DIR-QA member download failed: {name}: {last}")


def load_ldq(case: str, workdir: Path) -> dict[str, Any]:
    import SimpleITK as sitk

    files: dict[str, str] = {}
    rows: dict[str, np.ndarray] = {}
    for k in ("1", "2"):
        image_bytes = _ldq_member(f"{case}_image{k}.nii")
        (workdir / f"image{k}.nii").write_bytes(image_bytes)
        files[f"{case}_image{k}.nii"] = _sha256(image_bytes)
        text = _ldq_member(f"{case}_landmarks{k}.txt")
        files[f"{case}_landmarks{k}.txt"] = _sha256(text)
        rows[k] = open_lung._numeric_rows(text.decode("utf-8"))
    fixed = sitk.ReadImage(str(workdir / "image1.nii"), sitk.sitkFloat32)
    moving = sitk.ReadImage(str(workdir / "image2.nii"), sitk.sitkFloat32)
    fixed_geometry, moving_geometry = _geometry(fixed), _geometry(moving)
    readings = {
        "primary": open_lung.ldq_txt_to_index,
        "sensitivity_all_zero_based": open_lung.ldq_txt_to_index_sensitivity,
    }
    return {
        "fixed": fixed,
        "moving": moving,
        "fixed_points": {
            name: fixed_geometry.index_to_physical(read(rows["1"]))
            for name, read in readings.items()
        },
        "moving_points": {
            name: moving_geometry.index_to_physical(read(rows["2"]))
            for name, read in readings.items()
        },
        "prealignment": "geometric_centre_translation",
        "files_sha256": files,
    }


def _zip_member(archive_url: str, name: str, attempts: int = 6) -> bytes:
    from remotezip import RemoteZip

    last: Exception | None = None
    for attempt in range(attempts):
        try:
            with RemoteZip(archive_url) as archive:
                return archive.read(name)
        except Exception as exc:  # pragma: no cover - network
            last = exc
            time.sleep(30 * (attempt + 1))
    raise RuntimeError(f"archive member download failed: {name}: {last}")


def load_open_abdomen(cohort: str, case: str, workdir: Path) -> dict[str, Any]:
    """Abdominal-DIR-QA (``abd``) or Liver-DIR-QA (``liv``) case.

    Both images are put in an identity-direction frame with origin zero
    (``open_abdomen.identity_frame``); landmark rows are voxel indices, so they
    are mapped with the same frame. See ``docs/abdomen_liver_elastix_protocol.md``.
    """
    import SimpleITK as sitk

    number = open_abdomen.case_number(case)
    archive_url = open_abdomen.url(cohort)
    files: dict[str, str] = {}
    rows: dict[int, np.ndarray] = {}
    images: dict[int, Any] = {}
    source_frames: dict[str, Any] = {}
    skipped: dict[str, int] = {}
    for k in (1, 2):
        name = open_abdomen.member(cohort, "image", number, k)
        data = _zip_member(archive_url, name)
        suffix = ".nii.gz" if name.endswith(".gz") else ".nii"
        path = workdir / f"image{k}{suffix}"
        path.write_bytes(data)
        files[name] = _sha256(data)
        images[k] = sitk.ReadImage(str(path), sitk.sitkFloat32)
        source_frames[f"image{k}"] = open_abdomen.identity_frame(images[k])
        name = open_abdomen.member(cohort, "landmarks", number, k)
        text = _zip_member(archive_url, name)
        files[name] = _sha256(text)
        rows[k], skipped[f"landmarks{k}"] = open_abdomen.read_rows(text.decode("utf-8"))
    if len(rows[1]) != len(rows[2]):
        raise ValueError(f"landmark files differ in length: {len(rows[1])} vs {len(rows[2])}")
    fixed_geometry, moving_geometry = _geometry(images[1]), _geometry(images[2])
    readings = open_abdomen.READINGS[cohort]
    return {
        "fixed": images[1],
        "moving": images[2],
        "fixed_points": {
            name: fixed_geometry.index_to_physical(open_abdomen.rows_to_index(rows[1], shift))
            for name, shift in readings.items()
        },
        "moving_points": {
            name: moving_geometry.index_to_physical(open_abdomen.rows_to_index(rows[2], shift))
            for name, shift in readings.items()
        },
        "prealignment": "geometric_centre_translation",
        "source_frames": dict(source_frames, non_numeric_lines_skipped=skipped),
        "files_sha256": files,
    }


def load_case(cohort: str, case: str, workdir: Path) -> dict[str, Any]:
    if cohort == "popi":
        return load_popi(case, workdir)
    if cohort == "ldq":
        return load_ldq(case, workdir)
    if cohort in open_abdomen.COHORTS:
        return load_open_abdomen(cohort, case, workdir)
    if cohort == dirlab_study.COHORT:
        return dirlab_study.load_case(case, _dirlab_archives())
    if cohort == dirlab_copd.COHORT:
        return dirlab_copd.load_case(case, _copd_archives())
    if cohort == lung250.COHORT:
        root = _lung250_root()
        return lung250.load_case(case, root, lung250.read_landmarks(root / lung250.LANDMARK_FILE))
    raise ValueError(f"unknown cohort {cohort!r}")


def _lung250_root() -> Path:
    """Lung250M-4B images, masks and landmark file; kept on a private machine."""
    import os

    value = os.environ.get("TRUEMARGIN_LUNG250_ROOT")
    if not value:
        raise RuntimeError("set TRUEMARGIN_LUNG250_ROOT to the Lung250M-4B test folder")
    return Path(value).expanduser()


def _dirlab_archives() -> Path:
    """DIR-Lab packets live on a private machine; never in Git or Actions."""
    import os

    value = os.environ.get("TRUEMARGIN_DIRLAB_ARCHIVES")
    if not value:
        raise RuntimeError("set TRUEMARGIN_DIRLAB_ARCHIVES to the folder of CaseNPack.zip files")
    return Path(value)


def _copd_archives() -> Path:
    """DIR-Lab COPDgene packets live on a private machine; never in Git or Actions."""
    import os

    value = os.environ.get("TRUEMARGIN_COPD_ARCHIVES")
    if not value:
        raise RuntimeError("set TRUEMARGIN_COPD_ARCHIVES to the folder of copdN.zip files")
    return Path(value).expanduser()


def case_allowed(cohort: str, case: str) -> bool:
    """Lung cohorts have frozen lists; abdomen and liver cases come from the
    archive listing by the frozen rule, so any ``caseN`` id is accepted here."""
    if cohort == "popi":
        return case in open_lung.POPI_CASES
    if cohort == "ldq":
        return case in open_lung.LDQ_CASES
    if cohort == dirlab_study.COHORT:
        return case in dirlab_study.CASES
    if cohort == dirlab_copd.COHORT:
        return case in dirlab_copd.CASES
    if cohort == lung250.COHORT:
        return case in lung250.CASES
    try:
        open_abdomen.case_number(case)
    except ValueError:
        return False
    return cohort in open_abdomen.COHORTS


def _ice_per_landmark(
    forward: np.ndarray, reverse: np.ndarray, points_grid: np.ndarray, spacing: tuple
) -> np.ndarray:
    """Frozen ICE formula per landmark; NaN where the forward image leaves the grid."""
    upper = (np.asarray(forward.shape[1:][::-1], dtype=np.float64) - 1.0) * np.asarray(spacing)
    u_forward = comparators.sample_vector_physical(forward, points_grid, spacing)
    mapped = points_grid + u_forward
    inside = np.all(mapped >= 0.0, axis=1) & np.all(mapped <= upper, axis=1)
    values = np.full(len(points_grid), np.nan)
    if inside.any():
        u_reverse = comparators.sample_vector_physical(reverse, mapped[inside], spacing)
        values[inside] = np.linalg.norm(mapped[inside] + u_reverse - points_grid[inside], axis=1)
    return values


def _list(values: np.ndarray | None) -> list[float | None] | None:
    if values is None:
        return None
    return [
        round(float(v), 6) if np.isfinite(v) else None for v in np.asarray(values, dtype=np.float64)
    ]


def prepare_case(cohort: str, case: str, workdir: Path) -> dict[str, Any]:
    """Download one case, build the analysis grid and the record header."""
    import SimpleITK as sitk

    loaded = load_case(cohort, case, workdir)
    fixed_image, moving_image = loaded["fixed"], loaded["moving"]
    fixed_geometry, moving_geometry = _geometry(fixed_image), _geometry(moving_image)
    grid = open_lung.analysis_geometry(fixed_geometry)
    translation = (
        np.zeros(3)
        if loaded["prealignment"] == "identity"
        else open_lung.centre_translation(fixed_geometry, moving_geometry)
    )
    fixed_fill = float(sitk.GetArrayViewFromImage(fixed_image).min())
    moving_fill = float(sitk.GetArrayViewFromImage(moving_image).min())
    fixed_grid = open_lung.resample_to_grid(fixed_image, grid, np.zeros(3), fixed_fill)
    moving_grid = open_lung.resample_to_grid(moving_image, grid, translation, moving_fill)
    fixed_zyx = sitk.GetArrayFromImage(fixed_grid).astype(np.float64)
    moving_zyx = sitk.GetArrayFromImage(moving_grid).astype(np.float64)
    masks: dict[str, np.ndarray] = {}
    for key, image, shift in (
        ("fixed_mask_zyx", loaded.get("fixed_mask"), np.zeros(3)),
        ("moving_mask_zyx", loaded.get("moving_mask"), translation),
    ):
        if image is not None:
            resampled = sitk.Resample(
                image,
                list(grid.size_xyz),
                sitk.TranslationTransform(3, tuple(float(v) for v in shift)),
                sitk.sitkNearestNeighbor,
                list(grid.origin_xyz),
                list(grid.spacing_xyz),
                list(grid.direction),
                0,
                sitk.sitkUInt8,
            )
            masks[key] = (sitk.GetArrayFromImage(resampled) != 0).astype(np.uint8)
    spacing = grid.spacing_xyz
    extent = (np.asarray(grid.size_xyz, dtype=np.float64) - 1.0) * np.asarray(spacing)
    diagonal = float(np.linalg.norm(extent))

    record: dict[str, Any] = {
        "cohort": cohort,
        "case": case,
        "files_sha256": loaded["files_sha256"],
        "prealignment": loaded["prealignment"],
        **({"source_frames": loaded["source_frames"]} if "source_frames" in loaded else {}),
        "translation_xyz_mm": [float(v) for v in translation],
        "fixed_geometry": fixed_geometry.__dict__,
        "moving_geometry": moving_geometry.__dict__,
        "grid_geometry": grid.__dict__,
        "fill_values": {"fixed": fixed_fill, "moving": moving_fill},
        "software": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "simpleitk": sitk.Version_VersionString(),
            "threads": sitk.ProcessObject.GetGlobalDefaultNumberOfThreads(),
        },
    }

    return {
        "loaded": loaded,
        "grid": grid,
        "translation": translation,
        "fixed_zyx": fixed_zyx,
        "moving_zyx": moving_zyx,
        "spacing": spacing,
        "extent": extent,
        "diagonal": diagonal,
        "record": record,
        **masks,
    }


def run_case(cohort: str, case: str, workdir: Path) -> dict[str, Any]:
    started = time.time()
    prepared = prepare_case(cohort, case, workdir)
    fixed_zyx, moving_zyx = prepared["fixed_zyx"], prepared["moving_zyx"]
    spacing, diagonal = prepared["spacing"], prepared["diagonal"]
    record = prepared["record"]
    t0 = time.time()
    forward = hyper.run_hyperparameter_ensemble(
        fixed_zyx, moving_zyx, spacing=spacing, crop_diagonal_mm=diagonal
    )
    record["forward"] = {
        "complete": bool(forward.complete),
        "member_reasons": list(forward.member_reasons),
        "member_mean_displacement_mm": [float(v) for v in forward.member_mean_displacement_mm],
        "seconds": round(time.time() - t0, 1),
    }
    t0 = time.time()
    reverse = hyper.run_hyperparameter_ensemble(
        moving_zyx, fixed_zyx, spacing=spacing, crop_diagonal_mm=diagonal
    )
    record["reverse"] = {
        "complete": bool(reverse.complete),
        "member_reasons": list(reverse.member_reasons),
        "seconds": round(time.time() - t0, 1),
    }
    if not forward.complete:
        record["status"] = "target_incomplete"
        record["seconds_total"] = round(time.time() - started, 1)
        return record
    score_case(prepared, forward, reverse)
    record["seconds_total"] = round(time.time() - started, 1)
    return record


def score_case(prepared: dict[str, Any], forward: Any, reverse: Any) -> None:
    """Add per-landmark values to ``prepared['record']`` (forward must be complete)."""
    import SimpleITK as sitk

    loaded, grid, record = prepared["loaded"], prepared["grid"], prepared["record"]
    translation, spacing, extent = prepared["translation"], prepared["spacing"], prepared["extent"]
    fixed_zyx, moving_zyx = prepared["fixed_zyx"], prepared["moving_zyx"]
    assert forward.u_mean is not None and forward.sigma is not None

    jacobian_zyx: np.ndarray | None = None
    jacobian_failure: str | None = None
    try:
        displacement = sitk.GetImageFromArray(np.moveaxis(forward.u_mean, 0, -1), isVector=True)
        displacement.SetSpacing(spacing)
        jacobian_zyx = sitk.GetArrayFromImage(
            sitk.DisplacementFieldJacobianDeterminant(displacement, True)
        ).astype(np.float64)
    except Exception as exc:  # pragma: no cover - recorded, not raised
        jacobian_failure = f"{type(exc).__name__}:{exc}"

    readings: dict[str, Any] = {}
    for reading, fixed_source in loaded["fixed_points"].items():
        moving_source = loaded["moving_points"][reading]
        points_grid = open_lung.source_to_grid(fixed_source, grid)
        inside = open_lung.landmarks_inside(points_grid, grid)
        kept = points_grid[inside]
        outcomes = open_lung.landmark_outcomes(
            u_mean=forward.u_mean,
            sigma=forward.sigma,
            fixed_points_grid=kept,
            moving_points_source=moving_source[inside],
            grid=grid,
            translation_xyz=translation,
        )
        predicted = kept + comparators.sample_vector_physical(forward.u_mean, kept, spacing)
        predicted_inside = np.all(predicted >= 0.0, axis=1) & np.all(predicted <= extent, axis=1)
        residual = np.full(len(kept), np.nan)
        if predicted_inside.any():
            residual[predicted_inside] = np.abs(
                comparators.sample_scalar_physical(fixed_zyx, kept[predicted_inside], spacing)
                - comparators.sample_scalar_physical(
                    moving_zyx, predicted[predicted_inside], spacing
                )
            )
        jacobian = (
            np.abs(comparators.sample_scalar_physical(jacobian_zyx, kept, spacing) - 1.0)
            if jacobian_zyx is not None
            else None
        )
        ice = (
            _ice_per_landmark(forward.u_mean, reverse.u_mean, kept, spacing)
            if reverse.complete and reverse.u_mean is not None
            else None
        )
        readings[reading] = {
            "landmarks_total": int(len(points_grid)),
            "landmarks_outside_grid": int(np.sum(~inside)),
            "values": {
                "error_mm": _list(outcomes["error_mm"]),
                "initial_error_mm": _list(outcomes["initial_error_mm"]),
                "spread_mm": _list(outcomes["spread_mm"]),
                "displacement_mm": _list(outcomes["displacement_mm"]),
                "residual": _list(residual),
                "jacobian_deviation": _list(jacobian),
                "ice_mm": _list(ice),
            },
            "failures": {
                "jacobian": jacobian_failure,
                "ice": (
                    None
                    if ice is not None
                    else f"reverse_ensemble_incomplete:{record['reverse']['member_reasons']}"
                ),
            },
        }
    record["readings"] = readings
    record["status"] = "complete"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--cohort",
        choices=("popi", "ldq", "abd", "liv", "dirlab", "copd", "lung250"),
        required=True,
    )
    parser.add_argument("--case", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, default=Path("open_lung_work"))
    args = parser.parse_args(argv)
    if not case_allowed(args.cohort, args.case):
        parser.error(f"case {args.case!r} is not in the frozen {args.cohort} cohort")
    args.workdir.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    record = run_case(args.cohort, args.case, args.workdir)
    path = args.out / f"{args.cohort}_{args.case}.json"
    path.write_text(json.dumps(record, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(f"OPEN_LUNG_CASE status={record['status']} path={path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
