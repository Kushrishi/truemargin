"""Seed-only, offset-only and planned elastix ensembles on one Lung-DIR-QA case.

Usage::

    python scripts/perturbation_source_case.py run --case case1 --arm seed_only --out cases

Protocol: ``docs/perturbation_source_protocol.md``. Three nine-member forward
ensembles that differ only in what each member changes (start offset, elastix seed,
or both), scored with the unchanged ``open_lung_run_case.score_case``. The common
target is the error under the planned arm's mean field.
"""

from __future__ import annotations

import argparse
import copy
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
ARMS = ("planned", "seed_only", "offset_only")


def _runner() -> Any:
    spec = importlib.util.spec_from_file_location(
        "open_lung_run_case", SCRIPTS / "open_lung_run_case.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def member_plan(arm: str) -> list[tuple[np.ndarray, int]]:
    """(offset in mm, elastix seed) for each of the nine members of an arm."""
    zero = np.zeros(3)
    if arm == "planned":
        return [(eb.OFFSETS_MM[k], eb.RANDOM_SEED_BASE + k) for k in range(eb.MEMBERS)]
    if arm == "seed_only":
        return [(zero, eb.RANDOM_SEED_BASE + k) for k in range(eb.MEMBERS)]
    if arm == "offset_only":
        return [(eb.OFFSETS_MM[k], eb.RANDOM_SEED_BASE) for k in range(eb.MEMBERS)]
    raise ValueError(f"unknown arm {arm!r}")


def run_arm(
    register: Any, prepared: dict[str, Any], stages: list[Path], arm: str
) -> dict[str, Any]:
    """Nine members as the ensemble runs them; any failed member makes the arm incomplete."""
    fixed, moving = prepared["fixed_zyx"], prepared["moving_zyx"]
    expected = (3, *fixed.shape)
    kept, reasons, means, seconds = [], [], [], []
    for offset, seed in member_plan(arm):
        t0 = time.time()
        try:
            field = register(
                fixed,
                moving,
                spacing=prepared["spacing"],
                parameter_file=stages,
                offset_xyz=np.asarray(offset, dtype=np.float64),
                random_seed=int(seed),
            )
        except Exception as exc:  # recorded, as the ensemble runner does
            reasons.append(f"registration_exception:{type(exc).__name__}:{exc}")
            means.append(None)
            seconds.append(round(time.time() - t0, 1))
            continue
        seconds.append(round(time.time() - t0, 1))
        reason = ensemble.validate_member_field(
            field, expected_shape=expected, crop_diagonal_mm=prepared["diagonal"]
        )
        finite = field.shape == expected and bool(np.isfinite(field).all())
        means.append(float(np.sqrt(np.sum(field * field, axis=0)).mean()) if finite else None)
        reasons.append(reason or "ok")
        if reason is None:
            kept.append(field.astype(np.float32))
    out: dict[str, Any] = {
        "complete": len(kept) == eb.MEMBERS,
        "member_reasons": reasons,
        "member_mean_displacement_mm": means,
        "member_seconds": seconds,
        "members": [
            {"offset_mm": np.asarray(o, dtype=np.float64).tolist(), "seed": int(s)}
            for o, s in member_plan(arm)
        ],
    }
    if out["complete"]:
        u_mean, sigma = ensemble.summarize_fields_blockwise(kept)
        out["u_mean"], out["sigma"] = u_mean.astype(np.float64), sigma.astype(np.float64)
    return out


def score_arm(runner: Any, prepared: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """Per-landmark values for one arm, from the unchanged scoring code (forward only)."""
    local = dict(prepared)
    local["record"] = copy.deepcopy(prepared["record"])
    local["record"]["reverse"] = {"complete": False, "member_reasons": ["not_run_by_protocol"]}
    forward = SimpleNamespace(complete=True, u_mean=result["u_mean"], sigma=result["sigma"])
    reverse = SimpleNamespace(complete=False, u_mean=None, sigma=None)
    runner.score_case(local, forward, reverse)
    return {
        name: {k: reading["values"][k] for k in ("error_mm", "spread_mm", "initial_error_mm")}
        for name, reading in local["record"]["readings"].items()
    }


def reproduction(old: dict[str, Any], planned: dict[str, Any], values: dict[str, Any]) -> dict:
    """How closely the rerun planned arm matches the saved ensemble (reported, not a gate)."""
    recorded = np.asarray(old["forward"]["member_mean_displacement_mm"], dtype=np.float64)
    rerun = np.asarray(
        [np.nan if v is None else v for v in planned["member_mean_displacement_mm"]],
        dtype=np.float64,
    )
    old_spread = np.asarray(
        [np.nan if v is None else v for v in old["readings"]["primary"]["values"]["spread_mm"]],
        dtype=np.float64,
    )
    new_spread = np.asarray(
        [np.nan if v is None else v for v in values["primary"]["spread_mm"]], dtype=np.float64
    )
    same_count = old_spread.shape == new_spread.shape
    gap = np.abs(old_spread - new_spread) if same_count else np.asarray([np.nan])
    return {
        "max_member_mean_displacement_gap_mm": float(np.nanmax(np.abs(recorded - rerun))),
        "landmark_count_matches": bool(same_count),
        "median_landmark_spread_gap_mm": float(np.nanmedian(gap)) if same_count else None,
        "max_landmark_spread_gap_mm": float(np.nanmax(gap)) if same_count else None,
    }


def run(case: str, arm: str, out: Path, workdir: Path) -> dict[str, Any]:
    started = time.time()
    old = json.loads((ENSEMBLE_RECORDS / f"ldq_{case}.json").read_text(encoding="utf-8"))
    if old.get("status") != "complete":
        raise SystemExit(f"{case} has no complete ensemble record; not in the frozen set")
    runner = _runner()
    prepared = runner.prepare_case("ldq", case, workdir)
    if prepared["record"]["files_sha256"] != old["files_sha256"]:
        raise RuntimeError("source files differ from the ensemble record")
    stages = [eb.fetch_parameter_file(workdir / "Par0049_stdT-advanced.txt")]
    result = run_arm(eb.register_member, prepared, stages, arm)
    record: dict[str, Any] = {
        "case": case,
        "cohort": "ldq",
        "arm": arm,
        "protocol": "docs/perturbation_source_protocol.md",
        "direction": "forward",
        "files_sha256": old["files_sha256"],
        "backbone": {
            "parameter_url": eb.PARAMETER_URL,
            "parameter_sha256": eb.PARAMETER_SHA256,
            "threads": eb.THREADS,
        },
        **{k: v for k, v in result.items() if k not in ("u_mean", "sigma")},
    }
    record["status"] = "complete" if result["complete"] else "incomplete"
    if result["complete"]:
        record["readings"] = score_arm(runner, prepared, result)
        if arm == "planned":
            record["reproduction"] = reproduction(old, record, record["readings"])
    record["seconds_total"] = round(time.time() - started, 1)
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"ldq_{case}_{arm}.json"
    path.write_text(json.dumps(record, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return record


def cache(cases: list[str], out: Path, pause_s: float = 60.0) -> list[str]:
    """Fetch each needed Lung-DIR-QA file once, one at a time, with pauses (run notes).

    Infrastructure only: the files are the same archive members every job reads, and
    each job still checks their SHA-256 against the saved ensemble record."""
    runner = _runner()
    out.mkdir(parents=True, exist_ok=True)
    names = []
    for case in cases:
        if case not in open_lung.LDQ_CASES:
            raise SystemExit(f"{case!r} is not a Lung-DIR-QA case")
        for k in ("1", "2"):
            for name in (f"{case}_image{k}.nii", f"{case}_landmarks{k}.txt"):
                if not (out / name).exists():
                    (out / name).write_bytes(runner._ldq_member(name))
                    time.sleep(pause_s)
                names.append(name)
    return names


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("command", choices=("run", "cache"))
    parser.add_argument("--case", required=True, help="one case, or for cache a comma list")
    parser.add_argument("--arm", choices=ARMS)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, default=Path("open_lung_work"))
    args = parser.parse_args(argv)
    if args.command == "cache":
        names = cache(args.case.split(","), args.out)
        print(f"LDQ_CACHE files={len(names)}")
        return 0
    if args.arm is None:
        parser.error("--arm is required for run")
    if args.case not in open_lung.LDQ_CASES:
        parser.error(f"{args.case!r} is not a Lung-DIR-QA case")
    args.workdir.mkdir(parents=True, exist_ok=True)
    record = run(args.case, args.arm, args.out, args.workdir)
    print(f"PERTURBATION_SOURCE case={args.case} arm={args.arm} status={record['status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
