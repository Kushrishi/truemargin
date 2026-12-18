"""Steps 0 and 1 of ``docs/abdomen_good_registration_protocol.md`` (Mac only).

    masks   --cohort abd --case case1 --out masks --workdir W
            TotalSegmentator organ masks for both images, on the 2 mm grid.
    tune    --setting par0011+affine+mask --cohort abd --case case1 --masks masks --out tune
            One registration (no offset, seed RANDOM_SEED_BASE), forward, and its
            per-case mean landmark error. No uncertainty signal is computed.
    select  --tune tune --split results/abdomen_good/split.json --out step1.json

Step 2 (the ensemble test) has its own code, written and merged after step 1
fixes the setting.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import abdomen_good as ag
from truemargin import comparators, open_lung
from truemargin import elastix_backbone as eb

SCRIPTS = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location(
    "open_lung_run_case", SCRIPTS / "open_lung_run_case.py"
)
assert spec is not None and spec.loader is not None
RUNNER = importlib.util.module_from_spec(spec)
spec.loader.exec_module(RUNNER)


def _image_paths(workdir: Path) -> list[Path]:
    paths = []
    for k in (1, 2):
        found = sorted(workdir.glob(f"image{k}.nii*"))
        if len(found) != 1:
            raise FileNotFoundError(f"image{k} not found in {workdir}")
        paths.append(found[0])
    return paths


def _segment(image_path: Path, labels: tuple[str, ...], out: Path) -> np.ndarray:
    """Union of ``labels`` from TotalSegmentator, as a (z, y, x) array of the input grid."""
    import SimpleITK as sitk
    from totalsegmentator.python_api import totalsegmentator

    out.mkdir(parents=True, exist_ok=True)
    totalsegmentator(
        str(image_path),
        str(out),
        task="total",
        fast=True,
        roi_subset=list(labels),
        quiet=True,
        device="cpu",
    )
    union = None
    for label in labels:
        array = sitk.GetArrayFromImage(sitk.ReadImage(str(out / f"{label}.nii.gz"))) != 0
        union = array if union is None else (union | array)
    assert union is not None
    return union


def _to_grid(mask_zyx: np.ndarray, like, grid: open_lung.Geometry, shift: np.ndarray) -> np.ndarray:
    """Put a source-grid mask on the analysis grid (identity frame, origin 0), dilate."""
    import SimpleITK as sitk
    from scipy import ndimage

    image = sitk.GetImageFromArray(mask_zyx.astype(np.uint8))
    image.SetSpacing(like.GetSpacing())
    image.SetOrigin((0.0, 0.0, 0.0))  # same identity frame as the images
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
    inside = sitk.GetArrayFromImage(resampled) != 0
    if not inside.any():
        return inside
    distance = ndimage.distance_transform_edt(~inside, sampling=tuple(reversed(grid.spacing_xyz)))
    return np.asarray(distance <= ag.DILATE_MM)


def masks(cohort: str, case: str, workdir: Path, out: Path) -> dict[str, Any]:
    started = time.time()
    workdir.mkdir(parents=True, exist_ok=True)
    prepared = RUNNER.prepare_case(cohort, case, workdir)
    grid, shift = prepared["grid"], prepared["translation"]
    loaded = prepared["loaded"]
    labels = ag.MASK_LABELS[cohort]
    arrays, counts = {}, {}
    for key, path, like, offset in (
        ("fixed_mask_zyx", _image_paths(workdir)[0], loaded["fixed"], np.zeros(3)),
        ("moving_mask_zyx", _image_paths(workdir)[1], loaded["moving"], shift),
    ):
        source = _segment(path, labels, workdir / f"seg-{key}")
        arrays[key] = _to_grid(source, like, grid, offset).astype(np.uint8)
        counts[key] = int(arrays[key].sum())
    out.mkdir(parents=True, exist_ok=True)
    stem = f"{cohort}_{case}"
    np.savez_compressed(out / f"{stem}_masks.npz", **arrays)
    meta = {
        "cohort": cohort,
        "case": case,
        "labels": list(labels),
        "dilate_mm": ag.DILATE_MM,
        "totalsegmentator": ag.TOTALSEGMENTATOR,
        "voxels": counts,
        "failed": [k for k, v in counts.items() if v < ag.MIN_MASK_VOXELS],
        "grid_size_xyz": list(grid.size_xyz),
        "files_sha256": prepared["record"]["files_sha256"],
        "npz_sha256": hashlib.sha256((out / f"{stem}_masks.npz").read_bytes()).hexdigest(),
        "seconds": round(time.time() - started, 1),
    }
    (out / f"{stem}_masks.json").write_text(json.dumps(meta, sort_keys=True) + "\n", "utf-8")
    return meta


def _stages(setting: ag.Setting, folder: Path) -> list[Path]:
    par0011 = eb.fetch_breathhold_files(folder / "par0011")  # affine, bspline1, bspline2
    stages = [par0011[0]] if setting.affine else []
    if setting.bspline == "par0049":
        stages.append(eb.fetch_parameter_file(folder / "Par0049_stdT-advanced.txt"))
    else:
        stages.extend(par0011[1:])
    return stages


def tune(name: str, cohort: str, case: str, mask_dir: Path, workdir: Path, out: Path) -> dict:
    started = time.time()
    setting = {s.name: s for s in ag.SETTINGS}[name]
    workdir.mkdir(parents=True, exist_ok=True)
    prepared = RUNNER.prepare_case(cohort, case, workdir)
    grid, shift, spacing = prepared["grid"], prepared["translation"], prepared["spacing"]
    loaded = prepared["loaded"]
    record: dict[str, Any] = {"setting": name, "cohort": cohort, "case": case, "failed": None}
    mask = None
    if setting.mask:
        meta = json.loads((mask_dir / f"{cohort}_{case}_masks.json").read_text("utf-8"))
        if meta["files_sha256"] != prepared["record"]["files_sha256"]:
            raise RuntimeError("masks were made from different source files")
        if "fixed_mask_zyx" in meta["failed"]:
            record["failed"] = "mask_too_small"
        else:
            with np.load(mask_dir / f"{cohort}_{case}_masks.npz") as data:
                mask = data["fixed_mask_zyx"]
    if record["failed"] is None:
        try:
            u = eb.register_member(
                prepared["fixed_zyx"],
                prepared["moving_zyx"],
                spacing=spacing,
                parameter_file=_stages(setting, workdir / "parameters"),
                offset_xyz=np.zeros(3),
                random_seed=eb.RANDOM_SEED_BASE,
                **({} if mask is None else {"fixed_mask_zyx": mask}),
            )
        except Exception as exc:
            record["failed"] = f"registration_exception:{type(exc).__name__}:{exc}"
    if record["failed"] is None:
        points = open_lung.source_to_grid(loaded["fixed_points"]["primary"], grid)
        inside = open_lung.landmarks_inside(points, grid)
        kept = points[inside]
        moved = kept + comparators.sample_vector_physical(u, kept, spacing)
        moved_source = open_lung.grid_to_moving_source(moved, grid, shift)
        error = np.linalg.norm(moved_source - loaded["moving_points"]["primary"][inside], axis=1)
        record.update(
            mean_error_mm=float(error.mean()),
            landmarks=int(inside.sum()),
            landmarks_outside=int((~inside).sum()),
        )
    record["seconds"] = round(time.time() - started, 1)
    record["files_sha256"] = prepared["record"]["files_sha256"]
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{cohort}_{case}_{name.replace('+', '-')}.json"
    path.write_text(json.dumps(record, sort_keys=True) + "\n", encoding="utf-8")
    return record


def select(tune_dir: Path, split_path: Path, out: Path) -> dict:
    split = json.loads(split_path.read_text(encoding="utf-8"))
    records = {}
    for path in tune_dir.glob("*.json"):
        r = json.loads(path.read_text(encoding="utf-8"))
        records[(r["setting"], f"{r['cohort']}:{r['case']}")] = r
    result: dict[str, Any] = {"protocol": "docs/abdomen_good_registration_protocol.md"}
    for cohort in ("abd", "liv"):
        cases = [c for c in split["tune"] if c.startswith(cohort + ":")]
        errors = {}
        for s in ag.SETTINGS:
            values: list[float | None] = []
            for c in cases:
                r = records.get((s.name, c))
                values.append(None if r is None or r["failed"] else r["mean_error_mm"])
            errors[s.name] = values
        chosen = ag.select(errors)
        lung = float(np.median([v for v in errors[ag.LUNG_SETTING.name] if v is not None]))
        chosen_median = chosen["medians"].get(chosen["chosen"]) if chosen["chosen"] else None
        result[cohort] = {
            **chosen,
            "cases": len(cases),
            "lung_setting_median_mm": lung,
            "outcome": ag.step1_outcome(chosen_median, lung),
        }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="step", required=True)
    m = sub.add_parser("masks")
    t = sub.add_parser("tune")
    for p in (m, t):
        p.add_argument("--cohort", required=True, choices=("abd", "liv"))
        p.add_argument("--case", required=True)
        p.add_argument("--workdir", type=Path, required=True)
        p.add_argument("--out", type=Path, required=True)
    t.add_argument("--setting", required=True, choices=[s.name for s in ag.SETTINGS])
    t.add_argument("--masks", type=Path, required=True)
    s = sub.add_parser("select")
    s.add_argument("--tune", type=Path, required=True)
    s.add_argument("--split", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.step == "masks":
        print(json.dumps(masks(args.cohort, args.case, args.workdir, args.out)))
    elif args.step == "tune":
        split = json.loads(Path("results/abdomen_good/split.json").read_text(encoding="utf-8"))
        if f"{args.cohort}:{args.case}" not in split["tune"]:
            raise SystemExit("step 1 runs on tuning-half cases only")
        out = tune(args.setting, args.cohort, args.case, args.masks, args.workdir, args.out)
        print(json.dumps(out))
    else:
        print(json.dumps(select(args.tune, args.split, args.out), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
