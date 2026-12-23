"""Run ``docs/abdomen_second_family_plan.md``: ConvexAdam on the 15 abdomen tuning cases.

    python scripts/abdomen_second_family.py synthetic --root ROOT
    python scripts/abdomen_second_family.py run --root ROOT --step1-root STEP1
    python scripts/abdomen_second_family.py select --root ROOT --step1-root STEP1 --out OUT

``synthetic`` checks axis order, sign and units against known shifts and uses no
patient image. ``run`` needs that check to have passed, a clean checkout whose
commit is on ``origin/main``, and the pinned package; it saves fields and prints no
error. ``select`` reads landmarks, and only after every field and both repeats exist.
Test-half cases are refused everywhere. STEP1 is the step 1 folder (``data``, ``masks``).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import importlib.util
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import abdomen_convexadam as ac
from truemargin import comparators, open_lung

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SPLIT = REPO / "results/abdomen_good/split.json"
STEP1 = REPO / "results/abdomen_good/step1.json"
COHORT = "abd"
SPACING = (2.0, 2.0, 2.0)
# Shifts in voxels (x, y, z), every axis different. The second needs the wide search.
SYNTHETIC = (((9, -5, 3), (4, 6)), ((30, -9, 4), (6,)))
SYNTHETIC_MAX_MM = 2.0  # one voxel, median over the checked region


def _module(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def tuning_cases() -> list[str]:
    tune = json.loads(SPLIT.read_text("utf-8"))["tune"]
    return [c.split(":")[1] for c in tune if c.startswith(f"{COHORT}:")]


def _write(path: Path, content: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=1, sort_keys=True) + "\n", "utf-8")


def _method() -> Any:
    """The pinned ConvexAdam on the graphics card; anything else stops the run."""
    import torch
    from convexAdam.convex_adam_MIND import convex_adam_pt

    found = importlib.metadata.version("convexAdam")
    if found != ac.VERSION:
        raise SystemExit(f"convexAdam {found} is installed, the plan fixes {ac.VERSION}")
    if not torch.cuda.is_available():
        raise SystemExit("the plan runs on the graphics card, and none is visible")
    torch.manual_seed(ac.SEED)
    return convex_adam_pt


def _software() -> dict[str, str]:
    names = ("convexAdam", "torch", "numpy", "scipy", "SimpleITK", "nibabel")
    return {n: importlib.metadata.version(n) for n in names}


def _save_masks(folder: Path, fixed: np.ndarray, moving: np.ndarray) -> tuple[Path, Path]:
    """Masks as ConvexAdam reads them: files in array order, padded like the images."""
    import nibabel as nib

    folder.mkdir(parents=True, exist_ok=True)
    paths = (folder / "fixed_mask.nii.gz", folder / "moving_mask.nii.gz")
    for path, mask in zip(paths, (fixed, moving), strict=True):
        padded = ac.pad_to_multiple((mask != 0).astype(np.uint8))
        nib.save(nib.Nifti1Image(padded, np.eye(4)), path)
    return paths


# --- synthetic check --------------------------------------------------------------


def synthetic_pair(shift_xyz: tuple[int, int, int]) -> tuple[np.ndarray, np.ndarray]:
    """Two crops of one random texture; the true field is ``shift_xyz`` everywhere."""
    from scipy import ndimage

    shape = np.array((97, 110, 125))  # z, y, x, none divisible by six
    margin = 32
    rng = np.random.default_rng(ac.SEED)
    noise = rng.standard_normal(tuple(shape + 2 * margin))
    base = ndimage.gaussian_filter(noise, 2.0)
    base = 200.0 * base / base.std()

    def crop(start: np.ndarray) -> np.ndarray:
        return base[tuple(slice(a, a + n) for a, n in zip(start, shape, strict=True))]

    corner = np.array((margin,) * 3)
    # fixed(p) = moving(p + shift)
    return crop(corner), crop(corner - np.array(shift_xyz[::-1]))


def synthetic_error(field: np.ndarray, shift_xyz: tuple[int, int, int]) -> float:
    """Median error (mm) where the matching point is inside the moving image."""
    truth = np.asarray(shift_xyz) * np.asarray(SPACING)
    edge = 8
    region = []
    for n, s in zip(field.shape[1:], shift_xyz[::-1], strict=True):
        region.append(slice(edge + max(0, -s), n - edge - max(0, s)))
    inside = field[(slice(None), *region)]
    error = np.linalg.norm(inside - truth.reshape(3, 1, 1, 1), axis=0)
    return float(np.median(error))


def synthetic(root: Path, method: Any = None) -> dict[str, Any]:
    result: dict[str, Any] = {"software": _software() if method is None else {}, "checks": []}
    method = method or _method()
    for shift, searches in SYNTHETIC:
        fixed, moving = synthetic_pair(shift)
        whole = np.ones(fixed.shape, dtype=np.uint8)
        paths = _save_masks(root / "work/synthetic", whole, whole)
        for setting in ac.SETTINGS:
            if setting.search not in searches:
                continue
            masks = paths if setting.mask else None
            field = ac.register(method, fixed, moving, SPACING, setting, masks)
            error = synthetic_error(field, shift)
            result["checks"].append(
                {"setting": setting.name, "shift_voxels_xyz": shift, "median_error_mm": error}
            )
    result["passed"] = all(c["median_error_mm"] <= SYNTHETIC_MAX_MM for c in result["checks"])
    _write(root / "synthetic.json", result)
    return result


# --- registration -----------------------------------------------------------------


def _prepare(step1_root: Path, case: str, work: Path) -> dict[str, Any]:
    if case not in tuning_cases():
        raise SystemExit(f"{case} is not an abdomen tuning case")
    study = _module("abdomen_good_study")
    archive_name = _module("abdomen_good_local").ZIPS[COHORT][0]

    def member(_url: str, name: str, attempts: int = 1) -> bytes:
        with zipfile.ZipFile(step1_root / "data" / archive_name) as archive:
            return archive.read(name)

    study.RUNNER._zip_member = member
    work.mkdir(parents=True, exist_ok=True)
    prepared: dict[str, Any] = study.RUNNER.prepare_case(COHORT, case, work)
    return prepared


def _stem(case: str, setting: ac.Setting, repeat: int) -> str:
    return f"{case}_{setting.name.replace('+', '-')}_{repeat}"


def one(root: Path, step1_root: Path, case: str, setting: ac.Setting, repeat: int) -> None:
    started = time.time()
    stem = _stem(case, setting, repeat)
    prepared = _prepare(step1_root, case, root / f"work/{stem}")
    hashes = prepared["record"]["files_sha256"]
    record: dict[str, Any] = {"case": case, "setting": setting.name, "repeat": repeat}
    record.update(files_sha256=hashes, software=_software(), failed=None)
    masks = None
    if setting.mask:
        meta = json.loads((step1_root / f"masks/{COHORT}_{case}_masks.json").read_text("utf-8"))
        if meta["files_sha256"] != hashes:
            raise RuntimeError("masks were made from different source files")
        if meta["failed"]:
            record["failed"] = "mask_too_small"
        else:
            with np.load(step1_root / f"masks/{COHORT}_{case}_masks.npz") as data:
                masks = _save_masks(
                    root / f"work/{stem}", data["fixed_mask_zyx"], data["moving_mask_zyx"]
                )
    if record["failed"] is None:
        method = _method()
        try:
            field = ac.register(
                method,
                prepared["fixed_zyx"],
                prepared["moving_zyx"],
                prepared["spacing"],
                setting,
                masks,
            )
            (root / "fields").mkdir(parents=True, exist_ok=True)
            np.savez_compressed(root / f"fields/{stem}.npz", u=field.astype(np.float32))
        except Exception as exc:
            if type(exc).__name__ == "OutOfMemoryError":
                raise  # no record: the machine was short of memory, so it is tried again
            record["failed"] = f"registration_exception:{type(exc).__name__}:{exc}"
    record["seconds"] = round(time.time() - started, 1)
    _write(root / f"fields/{stem}.json", record)  # written last: the job reached its end


def jobs() -> list[tuple[str, ac.Setting, int]]:
    """60 registrations, then the same settings again on the two repeat cases."""
    first = [(c, s, 0) for c in tuning_cases() for s in ac.SETTINGS]
    return first + [(c, s, 1) for c in ac.REPEAT_CASES for s in ac.SETTINGS]


def _require_merged() -> str:
    def git(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True)

    if git("status", "--porcelain").stdout.strip():
        raise SystemExit("the checkout has uncommitted changes")
    if git("merge-base", "--is-ancestor", "HEAD", "origin/main").returncode:
        raise SystemExit("this commit is not on origin/main; merge the plan first")
    return git("rev-parse", "HEAD").stdout.strip()


def run(root: Path, step1_root: Path) -> int:
    commit = _require_merged()
    check = root / "synthetic.json"
    if not check.exists() or not json.loads(check.read_text("utf-8"))["passed"]:
        raise SystemExit("the synthetic check has not passed")
    _method()  # a wrong install stops here instead of counting as 68 failures
    _module("abdomen_good_local")._check_zips(step1_root)
    (root / "logs").mkdir(parents=True, exist_ok=True)
    failed = 0
    for case, setting, repeat in jobs():
        stem = _stem(case, setting, repeat)
        record = root / f"fields/{stem}.json"
        if record.exists():
            continue
        command = [sys.executable, __file__, "one", "--root", str(root), "--case", case]
        command += ["--step1-root", str(step1_root), "--setting", setting.name]
        command += ["--repeat", str(repeat)]
        for attempt in (1, 2):
            with (root / f"logs/{stem}.log").open("a") as log:
                status = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT).returncode
            line = {"job": stem, "exit": status, "record": record.exists(), "code": commit}
            with (root / "logs/jobs.jsonl").open("a") as stream:
                stream.write(json.dumps(line) + "\n")
            if record.exists():
                break
            if attempt == 2:
                failure = {"case": case, "setting": setting.name, "repeat": repeat}
                _write(record, {**failure, "failed": f"ended_twice_without_record:exit_{status}"})
                failed += 1
    print(f"SECOND_FAMILY_RUN ended_twice_without_record={failed} of {len(jobs())}", flush=True)
    return failed


# --- after every registration has ended -------------------------------------------


def repeatability(root: Path) -> list[dict[str, Any]]:
    """Largest and median distance (mm) between the two runs, before any error is read."""
    rows = []
    for case in ac.REPEAT_CASES:
        for setting in ac.SETTINGS:
            paths = [root / f"fields/{_stem(case, setting, k)}.npz" for k in (0, 1)]
            row: dict[str, Any] = {"case": case, "setting": setting.name}
            if all(p.exists() for p in paths):
                a, b = (np.load(p)["u"].astype(np.float64) for p in paths)
                gap = np.linalg.norm(a - b, axis=0)
                row.update(median_mm=float(np.median(gap)), max_mm=float(gap.max()))
            else:
                row["failed"] = True
            rows.append(row)
    return rows


def _mean_error(prepared: dict[str, Any], field: np.ndarray) -> dict[str, Any]:
    """Step 1's score (``abdomen_good_study.tune``): mean landmark error, primary reading."""
    grid, loaded = prepared["grid"], prepared["loaded"]
    points = open_lung.source_to_grid(loaded["fixed_points"]["primary"], grid)
    inside = open_lung.landmarks_inside(points, grid)
    kept = points[inside]
    moved = kept + comparators.sample_vector_physical(field, kept, prepared["spacing"])
    moved_source = open_lung.grid_to_moving_source(moved, grid, prepared["translation"])
    error = np.linalg.norm(moved_source - loaded["moving_points"]["primary"][inside], axis=1)
    return {
        "mean_error_mm": float(error.mean()),
        "landmarks": int(inside.sum()),
        "landmarks_outside": int((~inside).sum()),
    }


def select(root: Path, step1_root: Path, out: Path) -> dict[str, Any]:
    absent = [_stem(*j) for j in jobs() if not (root / f"fields/{_stem(*j)}.json").exists()]
    if absent:
        raise SystemExit(f"{len(absent)} registrations have not ended: {absent[:5]}")
    repeats = repeatability(root)
    _write(root / "repeatability.json", {"repeats": repeats})
    errors: dict[str, list[float | None]] = {s.name: [] for s in ac.SETTINGS}
    records = []
    for case in tuning_cases():
        prepared = _prepare(step1_root, case, root / f"work/{case}-score")
        for setting in ac.SETTINGS:
            stem = _stem(case, setting, 0)
            record = json.loads((root / f"fields/{stem}.json").read_text("utf-8"))
            if record["failed"] is None:
                with np.load(root / f"fields/{stem}.npz") as data:
                    record.update(_mean_error(prepared, data["u"]))
            errors[setting.name].append(record.get("mean_error_mm"))
            records.append(record)
    step1 = json.loads(STEP1.read_text("utf-8"))[COHORT]
    result = {
        "protocol": "docs/abdomen_second_family_plan.md",
        "cases": len(tuning_cases()),
        **ac.select(errors, step1["lung_setting_median_mm"]),
        "step1": {k: step1[k] for k in ("chosen", "medians", "outcome")},
        "settings_tried_on_these_cases": len(step1["medians"]) + len(ac.SETTINGS),
        "repeatability": repeats,
        "records": records,
    }
    _write(out, result)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("synthetic", "run", "one", "select"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--step1-root", type=Path)
    parser.add_argument("--out", type=Path)
    parser.add_argument("--case")
    parser.add_argument("--setting", choices=[s.name for s in ac.SETTINGS])
    parser.add_argument("--repeat", type=int, choices=(0, 1), default=0)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.what == "synthetic":
        result = synthetic(root)
        print(json.dumps(result, indent=1))
        return 0 if result["passed"] else 1
    if args.step1_root is None:
        parser.error("--step1-root is needed")
    step1_root = args.step1_root.resolve()
    if args.what == "run":
        return 1 if run(root, step1_root) else 0
    if args.what == "one":
        setting = {s.name: s for s in ac.SETTINGS}[args.setting]
        one(root, step1_root, args.case, setting, args.repeat)
        return 0
    if args.out is None:
        parser.error("--out is needed")
    result = select(root, step1_root, args.out)
    print(json.dumps({k: v for k, v in result.items() if k != "records"}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
