"""Single forward-reverse pair round trip on one Lung-DIR-QA case.

Usage::

    python scripts/round_trip_pair_case.py pair --case case1 --out results/round_trip_pair/cases
    python scripts/round_trip_pair_case.py figure --case case24 --out results/round_trip_pair

Protocol: ``docs/round_trip_pair_protocol.md``. ``pair`` runs member 0 of the
elastix offset ensemble once forward and once reverse, checks that it reproduces
the existing record's member 0, and scores the pair with the unchanged
``open_lung_run_case.score_case``. ``figure`` reruns the nine-member forward
ensemble of the pre-chosen figure case and saves one coronal slice.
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
from truemargin import ensemble, open_lung

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ENSEMBLE_RECORDS = ROOT / "results" / "open_lung_elastix" / "cases"
DISPLACEMENT_TOLERANCE_MM = 0.05
INITIAL_ERROR_TOLERANCE_MM = 1e-5
FIGURE_CASE = "case24"
FIGURE_HALF_WIDTH_MM = 4.0


def _runner() -> Any:
    spec = importlib.util.spec_from_file_location(
        "open_lung_run_case", SCRIPTS / "open_lung_run_case.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUNNER = _runner()


def ensemble_record(case: str) -> dict[str, Any]:
    return json.loads((ENSEMBLE_RECORDS / f"ldq_{case}.json").read_text(encoding="utf-8"))


def check_reproduction(
    old: dict[str, Any], displacement: dict[str, float], new_values: dict[str, Any]
) -> dict[str, Any]:
    """Compare member 0 and the landmark set with the existing ensemble record."""
    checks: dict[str, Any] = {}
    for direction, value in displacement.items():
        recorded = float(old[direction]["member_mean_displacement_mm"][0])
        checks[f"{direction}_member0_mean_displacement_mm"] = {
            "recorded": recorded,
            "rerun": value,
            "ok": bool(abs(recorded - value) <= DISPLACEMENT_TOLERANCE_MM),
        }
    old_init = np.asarray(
        [
            np.nan if v is None else v
            for v in old["readings"]["primary"]["values"]["initial_error_mm"]
        ]
    )
    new_init = np.asarray(
        [np.nan if v is None else v for v in new_values["initial_error_mm"]], dtype=np.float64
    )
    same_shape = old_init.shape == new_init.shape
    same = bool(
        same_shape
        and np.array_equal(np.isnan(old_init), np.isnan(new_init))
        and np.nanmax(np.abs(old_init - new_init)) <= INITIAL_ERROR_TOLERANCE_MM
    )
    checks["landmarks_identical"] = {"ok": same, "landmarks": int(new_init.size)}
    checks["ok"] = all(v["ok"] for v in checks.values() if isinstance(v, dict))
    return checks


def pair(case: str, out: Path, workdir: Path) -> dict[str, Any]:
    started = time.time()
    old = ensemble_record(case)
    if old.get("status") != "complete":
        raise SystemExit(f"{case} has no complete ensemble record; not in the frozen set")
    prepared = RUNNER.prepare_case("ldq", case, workdir)
    if prepared["record"]["files_sha256"] != old["files_sha256"]:
        raise RuntimeError("source files differ from the ensemble record")
    stages = [eb.fetch_parameter_file(workdir / "Par0049_stdT-advanced.txt")]
    fields: dict[str, SimpleNamespace] = {}
    displacement: dict[str, float] = {}
    meta: dict[str, Any] = {}
    for direction in ("forward", "reverse"):
        fixed, moving = prepared["fixed_zyx"], prepared["moving_zyx"]
        if direction == "reverse":
            fixed, moving = moving, fixed
        t0 = time.time()
        reason = "ok"
        try:
            field = eb.register_member(
                fixed,
                moving,
                spacing=prepared["spacing"],
                parameter_file=stages,
                offset_xyz=eb.OFFSETS_MM[0],
                random_seed=eb.RANDOM_SEED_BASE,
            )
            invalid = ensemble.validate_member_field(
                field, expected_shape=(3, *fixed.shape), crop_diagonal_mm=prepared["diagonal"]
            )
            reason = invalid or "ok"
        except Exception as exc:  # recorded, as the ensemble runner does
            reason = f"registration_exception:{type(exc).__name__}:{exc}"
        meta[direction] = {
            "complete": reason == "ok",
            "member_reason": reason,
            "seconds": round(time.time() - t0, 1),
            "offset_mm": eb.OFFSETS_MM[0].tolist(),
            "random_seed": eb.RANDOM_SEED_BASE,
        }
        if reason != "ok":
            break
        displacement[direction] = float(np.sqrt(np.sum(field * field, axis=0)).mean())
        # The ensemble stores members as float32 before averaging; do the same.
        u = field.astype(np.float32).astype(np.float64)
        fields[direction] = SimpleNamespace(complete=True, u_mean=u, sigma=np.zeros(fixed.shape))
    record = prepared["record"]
    record["backbone"] = {
        "name": "elastix_Par0049_stdT-advanced_member0_pair",
        "parameter_url": eb.PARAMETER_URL,
        "parameter_sha256": eb.PARAMETER_SHA256,
        "itk_elastix": _elastix_version(),
        "threads": eb.THREADS,
    }
    record.update(meta)
    if len(fields) < 2:
        record["status"] = "pair_incomplete"
    else:
        RUNNER.score_case(prepared, fields["forward"], fields["reverse"])
        values = record["readings"]["primary"]["values"]
        values.pop("spread_mm", None)  # zero by construction for one member
        record["reproduction"] = check_reproduction(old, displacement, values)
        record["status"] = "complete" if record["reproduction"]["ok"] else "not_reproduced"
    record["seconds_total"] = round(time.time() - started, 1)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"ldq_{case}.json"
    path.write_text(json.dumps(record, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return record


def figure(case: str, out: Path, workdir: Path) -> Path:
    if case != FIGURE_CASE:
        raise SystemExit(f"the frozen figure case is {FIGURE_CASE}")
    old = ensemble_record(case)
    prepared = RUNNER.prepare_case("ldq", case, workdir)
    if prepared["record"]["files_sha256"] != old["files_sha256"]:
        raise RuntimeError("source files differ from the ensemble record")
    stages = [eb.fetch_parameter_file(workdir / "Par0049_stdT-advanced.txt")]
    result = eb.run_elastix_ensemble(
        prepared["fixed_zyx"],
        prepared["moving_zyx"],
        spacing=prepared["spacing"],
        crop_diagonal_mm=prepared["diagonal"],
        parameter_file=stages,
    )
    if not result.complete:
        raise RuntimeError("figure ensemble incomplete")
    recorded = np.asarray(old["forward"]["member_mean_displacement_mm"], dtype=np.float64)
    reproduced = bool(
        np.max(np.abs(recorded - np.asarray(result.member_mean_displacement_mm)))
        <= DISPLACEMENT_TOLERANCE_MM
    )
    grid = prepared["grid"]
    spacing = np.asarray(grid.spacing_xyz, dtype=np.float64)
    points = open_lung.source_to_grid(prepared["loaded"]["fixed_points"]["primary"], grid)
    inside = open_lung.landmarks_inside(points, grid)
    kept = points[inside]
    values = old["readings"]["primary"]["values"]
    if len(kept) != len(values["error_mm"]):
        raise RuntimeError("landmark count differs from the ensemble record")
    y_mm = float(np.median(kept[:, 1]))
    row = int(round(y_mm / spacing[1]))
    near = np.abs(kept[:, 1] - row * spacing[1]) <= FIGURE_HALF_WIDTH_MM
    magnitude = np.asarray(result.sigma, dtype=np.float64)  # disagreement, (z, y, x)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"figure_{case}.npz"
    np.savez_compressed(
        path,
        fixed_slice=prepared["fixed_zyx"][:, row, :].astype(np.float32),
        disagreement_slice=magnitude[:, row, :].astype(np.float32),
        spacing_xyz=spacing,
        row=row,
        landmark_xz_mm=kept[near][:, [0, 2]],
        landmark_error_mm=np.asarray(
            [
                np.nan if v is None else v
                for v in np.asarray(values["error_mm"], dtype=object)[near]
            ],
            dtype=np.float64,
        ),
        landmark_spread_mm=np.asarray(
            [
                np.nan if v is None else v
                for v in np.asarray(values["spread_mm"], dtype=object)[near]
            ],
            dtype=np.float64,
        ),
        reproduced=reproduced,
        case_rho=float(
            json.loads(
                (ROOT / "results/open_lung_elastix/summary.json").read_text(encoding="utf-8")
            )["cohorts"]["ldq"]["primary"]["cases"][case]["signals"]["spread"]["rho"]
        ),
    )
    return path


def _elastix_version() -> str:
    try:
        from importlib.metadata import version

        return version("itk-elastix")
    except Exception:  # pragma: no cover - metadata missing
        return "unknown"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("pair", "figure"))
    parser.add_argument("--case", required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, default=Path("open_lung_work"))
    args = parser.parse_args(argv)
    if args.case not in open_lung.LDQ_CASES:
        parser.error(f"{args.case!r} is not a Lung-DIR-QA case")
    args.workdir.mkdir(parents=True, exist_ok=True)
    if args.command == "pair":
        record = pair(args.case, args.out, args.workdir)
        print(f"ROUND_TRIP_PAIR case={args.case} status={record['status']}")
    else:
        path = figure(args.case, args.out, args.workdir)
        print(f"ROUND_TRIP_FIGURE wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
