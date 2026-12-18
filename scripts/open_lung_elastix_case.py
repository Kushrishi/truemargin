"""Run the elastix offset ensemble on one open lung case, in two steps.

Usage::

    python scripts/open_lung_elastix_case.py register --cohort popi --case bl \\
        --direction forward --out fields/
    python scripts/open_lung_elastix_case.py register --cohort popi --case bl \\
        --direction reverse --out fields/
    python scripts/open_lung_elastix_case.py score --cohort popi --case bl \\
        --fields fields/ --out results/open_lung_elastix/cases

The protocol is ``docs/open_lung_elastix_protocol.md``. One direction of nine
elastix registrations does not fit with the other in one six-hour Actions job
on the largest cases, so each direction is its own job. ``register`` writes the
mean field (and, forward only, the spread) as float32 NPZ with a JSON sidecar.
``score`` downloads the case again, checks the file hashes match the ones the
register step saw, and scores the landmarks with the unchanged baseline code
(``open_lung_run_case.score_case``).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import numpy as np

from truemargin import elastix_backbone as eb

SCRIPTS = Path(__file__).resolve().parent


def _runner() -> Any:
    spec = importlib.util.spec_from_file_location(
        "open_lung_run_case", SCRIPTS / "open_lung_run_case.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUNNER = _runner()


# Cohorts that use the breath-hold setting of docs/breathhold_elastix_protocol.md.
BREATHHOLD_COHORTS = ("lung250",)


def _backbone_meta(cohort: str) -> dict[str, Any]:
    if cohort in BREATHHOLD_COHORTS:
        return {
            "name": "elastix_Par0011_affine_bspline_lung_mask_offset_ensemble",
            "parameter_urls": [eb.ZOO_RAW + rel for rel, _ in eb.BREATHHOLD_FILES],
            "parameter_sha256": [sha for _, sha in eb.BREATHHOLD_FILES],
        }
    return {
        "name": "elastix_Par0049_stdT-advanced_offset_ensemble",
        "parameter_url": eb.PARAMETER_URL,
        "parameter_sha256": eb.PARAMETER_SHA256,
    }


def _stem(cohort: str, case: str, direction: str) -> str:
    return f"{cohort}_{case}_{direction}"


def _elastix_version() -> str:
    try:
        from importlib.metadata import version

        return version("itk-elastix")
    except Exception:  # pragma: no cover - metadata missing
        return "unknown"


def register(
    cohort: str, case: str, direction: str, out: Path, workdir: Path, parameter_file: Path | None
) -> dict[str, Any]:
    started = time.time()
    prepared = RUNNER.prepare_case(cohort, case, workdir)
    breathhold = cohort in BREATHHOLD_COHORTS
    if parameter_file is not None:
        stages = [parameter_file]
    elif breathhold:
        stages = eb.fetch_breathhold_files(workdir / "breathhold")
    else:
        stages = [eb.fetch_parameter_file(workdir / "Par0049_stdT-advanced.txt")]
    fixed, moving = prepared["fixed_zyx"], prepared["moving_zyx"]
    mask = prepared.get("fixed_mask_zyx")
    if direction == "reverse":
        fixed, moving = moving, fixed
        mask = prepared.get("moving_mask_zyx")
    if breathhold and mask is None:
        raise RuntimeError(f"{cohort} needs lung masks for the breath-hold setting")
    result = eb.run_elastix_ensemble(
        fixed,
        moving,
        spacing=prepared["spacing"],
        crop_diagonal_mm=prepared["diagonal"],
        parameter_file=stages,
        fixed_mask_zyx=mask if breathhold else None,
    )
    meta = {
        "cohort": cohort,
        "case": case,
        "direction": direction,
        "complete": bool(result.complete),
        "member_reasons": list(result.member_reasons),
        "member_mean_displacement_mm": [float(v) for v in result.member_mean_displacement_mm],
        "member_seconds": list(result.member_seconds),
        "offsets_mm": eb.OFFSETS_MM.tolist(),
        "random_seeds": [eb.RANDOM_SEED_BASE + k for k in range(eb.MEMBERS)],
        **_backbone_meta(cohort),
        "parameter_files": [p.name for p in stages],
        "fixed_mask": bool(breathhold),
        "itk_elastix": _elastix_version(),
        "threads": eb.THREADS,
        "files_sha256": prepared["record"]["files_sha256"],
        "grid_size_xyz": list(prepared["grid"].size_xyz),
        "seconds": round(time.time() - started, 1),
    }
    out.mkdir(parents=True, exist_ok=True)
    stem = _stem(cohort, case, direction)
    if result.complete:
        arrays = {"u_mean": result.u_mean.astype(np.float32)}
        if direction == "forward":
            arrays["sigma"] = result.sigma.astype(np.float32)
        np.savez_compressed(out / f"{stem}.npz", **arrays)
    (out / f"{stem}.json").write_text(json.dumps(meta, sort_keys=True) + "\n", encoding="utf-8")
    return meta


def _load_direction(fields: Path, cohort: str, case: str, direction: str) -> SimpleNamespace:
    stem = _stem(cohort, case, direction)
    meta_path = fields / f"{stem}.json"
    if not meta_path.exists():
        return SimpleNamespace(complete=False, u_mean=None, sigma=None, meta=None)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    if not meta["complete"]:
        return SimpleNamespace(complete=False, u_mean=None, sigma=None, meta=meta)
    with np.load(fields / f"{stem}.npz") as data:
        u_mean = data["u_mean"].astype(np.float64)
        sigma = data["sigma"].astype(np.float64) if "sigma" in data else None
    return SimpleNamespace(complete=True, u_mean=u_mean, sigma=sigma, meta=meta)


def score(cohort: str, case: str, fields: Path, out: Path, workdir: Path) -> dict[str, Any]:
    started = time.time()
    prepared = RUNNER.prepare_case(cohort, case, workdir)
    record = prepared["record"]
    record["backbone"] = {
        **_backbone_meta(cohort),
        "members": eb.MEMBERS,
        "offset_range_mm": eb.OFFSET_RANGE_MM,
        "offset_seed": eb.OFFSET_SEED,
    }
    forward = _load_direction(fields, cohort, case, "forward")
    reverse = _load_direction(fields, cohort, case, "reverse")
    for name, part in (("forward", forward), ("reverse", reverse)):
        record[name] = (
            part.meta
            if part.meta is not None
            else {"complete": False, "missing": True, "member_reasons": []}
        )
        if part.meta is not None and part.meta["files_sha256"] != record["files_sha256"]:
            raise RuntimeError(f"{name} fields were computed from different source files")
        if part.meta is not None and part.meta["grid_size_xyz"] != list(prepared["grid"].size_xyz):
            raise RuntimeError(f"{name} fields were computed on a different grid")
    if not forward.complete:
        record["status"] = "target_incomplete"
    else:
        RUNNER.score_case(prepared, forward, reverse)
    record["seconds_total"] = round(time.time() - started, 1)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{cohort}_{case}.json"
    path.write_text(json.dumps(record, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("register", "score"):
        p = sub.add_parser(name)
        p.add_argument(
            "--cohort",
            choices=("popi", "ldq", "abd", "liv", "dirlab", "copd", "lung250"),
            required=True,
        )
        p.add_argument("--case", required=True)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--workdir", type=Path, default=Path("open_lung_work"))
        if name == "register":
            p.add_argument("--direction", choices=("forward", "reverse"), required=True)
            p.add_argument("--parameter-file", type=Path, default=None)
        else:
            p.add_argument("--fields", type=Path, required=True)
    args = parser.parse_args(argv)
    if not RUNNER.case_allowed(args.cohort, args.case):
        parser.error(f"case {args.case!r} is not in the frozen {args.cohort} cohort")
    args.workdir.mkdir(parents=True, exist_ok=True)
    if args.command == "register":
        meta = register(
            args.cohort, args.case, args.direction, args.out, args.workdir, args.parameter_file
        )
        print(f"OPEN_LUNG_ELASTIX_REGISTER complete={meta['complete']} seconds={meta['seconds']}")
    else:
        record = score(args.cohort, args.case, args.fields, args.out, args.workdir)
        print(f"OPEN_LUNG_ELASTIX_CASE status={record['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
