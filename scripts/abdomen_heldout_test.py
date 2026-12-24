"""Run ``docs/abdomen_heldout_plan.md``: the ConvexAdam ensemble on held-out abdomen cases.

    python scripts/abdomen_heldout_test.py check --root ROOT --step1-root STEP1
    python scripts/abdomen_heldout_test.py memory --root ROOT --step1-root STEP1
    python scripts/abdomen_heldout_test.py control --root ROOT --step1-root STEP1 --out OUT
    python scripts/abdomen_heldout_test.py run --root ROOT --step1-root STEP1
    python scripts/abdomen_heldout_test.py analyze --root ROOT --out OUT

``check`` uses two tuning cases, runs the ensemble twice and reads no landmark.
``memory`` runs one member on random numbers the size of the largest held-out case.
``control`` is the blur control on the 15 tuning cases; it reads their landmarks.
``run`` refuses to start unless the checkout is clean and its commit is on
``origin/main``. It registers and scores the 15 held-out cases and prints no error and
no ranking. ``analyze`` applies the frozen tests once every job has ended. The scoring
and test code is the one used for liver (``abdomen_good_step2.py``).
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import abdomen_good_step2 as step2  # noqa: E402
import abdomen_second_family as family  # noqa: E402

from truemargin import abdomen_convexadam as ac  # noqa: E402
from truemargin import elastix_backbone as eb  # noqa: E402
from truemargin import open_abdomen, open_lung  # noqa: E402

COHORT = "abd"
DIRECTIONS = ("forward", "reverse")
STEPS = (*DIRECTIONS, "blur", "score")  # blur: the secondary the blur control called for
SPACING = (2.0, 2.0, 2.0)
PLAN = "docs/abdomen_heldout_plan.md"


def heldout_cases() -> list[str]:
    split = json.loads(family.SPLIT.read_text("utf-8"))
    return [c.split(":")[1] for c in split["test"] if c.startswith(f"{COHORT}:")]


def _backbone(_cohort: str = COHORT) -> dict[str, Any]:
    return {
        "name": "convexadam_mind_offset_ensemble",
        "setting": ac.TEST_SETTING.name,
        "version": ac.VERSION,
        "wheel_sha256": ac.WHEEL_SHA256,
    }


def _scorer(step1_root: Path) -> Any:
    """The unchanged case runner, reading the checked local archive."""
    runner = family._module("open_lung_elastix_case")
    archive_name = family._module("abdomen_good_local").ZIPS[COHORT][0]

    def member(_url: str, name: str, attempts: int = 1) -> bytes:
        with zipfile.ZipFile(step1_root / "data" / archive_name) as archive:
            return archive.read(name)

    runner.RUNNER._zip_member = member
    runner._backbone_meta = _backbone
    return runner


def _output(root: Path, step: str, case: str) -> Path:
    if step == "blur":
        return root / f"blur/{COHORT}_{case}.json"
    folder = "cases" if step == "score" else "fields"
    suffix = "" if step == "score" else f"_{step}"
    return root / folder / f"{COHORT}_{case}{suffix}.json"


def register(root: Path, step1_root: Path, case: str, direction: str) -> None:
    started = time.time()
    runner = _scorer(step1_root)
    work = root / f"work/{case}-{direction}"
    work.mkdir(parents=True, exist_ok=True)
    prepared = runner.RUNNER.prepare_case(COHORT, case, work)
    fixed, moving = prepared["fixed_zyx"], prepared["moving_zyx"]
    if direction == "reverse":
        fixed, moving = moving, fixed
    meta: dict[str, Any] = {
        "cohort": COHORT,
        "case": case,
        "direction": direction,
        **_backbone(),
        "offsets_mm": eb.OFFSETS_MM.tolist(),
        "files_sha256": prepared["record"]["files_sha256"],
        "grid_size_xyz": list(prepared["grid"].size_xyz),
    }
    # Kept so that a job that dies twice can still be recorded as a failed direction.
    family._write(work / "started.json", meta)
    meta["software"] = family._software()
    result = ac.run_ensemble(
        family._method(), fixed, moving, prepared["spacing"], prepared["diagonal"], eb.OFFSETS_MM
    )
    meta.update(complete=result["complete"], member_reasons=result["member_reasons"])
    if result["complete"]:
        arrays = {"u_mean": result["u_mean"].astype(np.float32)}
        if direction == "forward":
            arrays["sigma"] = result["sigma"].astype(np.float32)
        (root / "fields").mkdir(parents=True, exist_ok=True)
        np.savez_compressed(root / f"fields/{COHORT}_{case}_{direction}.npz", **arrays)
    meta["seconds"] = round(time.time() - started, 1)
    family._write(_output(root, direction, case), meta)  # last: the job reached its end


def blur_arm(root: Path, step1_root: Path, case: str) -> None:
    """Fixed secondary: the blur-only ensemble, forward, kept at the landmarks only."""
    work = root / f"work/{case}-blur"
    work.mkdir(parents=True, exist_ok=True)
    prepared = _scorer(step1_root).RUNNER.prepare_case(COHORT, case, work)
    meta: dict[str, Any] = {"cohort": COHORT, "case": case, "arm": "blur", **_backbone()}
    meta["files_sha256"] = prepared["record"]["files_sha256"]
    family._write(work / "started.json", meta)
    result = ac.run_ensemble(
        family._method(),
        prepared["fixed_zyx"],
        prepared["moving_zyx"],
        prepared["spacing"],
        prepared["diagonal"],
        eb.OFFSETS_MM,
        "blur",
    )
    meta.update(complete=result["complete"], member_reasons=result["member_reasons"])
    if result["complete"]:
        meta.update(landmark_values(prepared, result))
    family._write(_output(root, "blur", case), meta)


def score(root: Path, step1_root: Path, case: str) -> None:
    work = root / f"work/{case}-score"
    work.mkdir(parents=True, exist_ok=True)
    _scorer(step1_root).score(COHORT, case, root / "fields", root / "cases", work)


def run(root: Path, step1_root: Path) -> int:
    commit = family._require_merged()
    family._method()
    family._module("abdomen_good_local")._check_zips(step1_root)
    (root / "logs").mkdir(parents=True, exist_ok=True)
    cases = heldout_cases()
    for step, case in [(s, c) for c in cases for s in STEPS]:
        output = _output(root, step, case)
        command = [sys.executable, __file__, "one", "--root", str(root), "--case", case]
        command += ["--step1-root", str(step1_root), "--step", step]
        for _ in range(0 if output.exists() else 2):
            started = time.time()
            with (root / f"logs/{case}-{step}.log").open("a") as log:
                status = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT).returncode
            line = {"job": f"{case}-{step}", "exit": status, "record": output.exists()}
            line.update(code=commit, seconds=round(time.time() - started, 1))
            with (root / "logs/jobs.jsonl").open("a") as stream:
                stream.write(json.dumps(line) + "\n")
            if output.exists():
                break
        if not output.exists():
            begun = root / f"work/{case}-{step}/started.json"
            if step == "score" or not begun.exists():
                raise SystemExit(f"{case}-{step} stopped before registering; see its log")
            meta = json.loads(begun.read_text("utf-8"))
            meta.update(complete=False, member_reasons=["ended_twice_without_record"])
            family._write(output, meta)
    print(f"HELDOUT_RUN ended={len(cases)} of {len(cases)}", flush=True)
    return 0


def check(root: Path, step1_root: Path) -> dict[str, Any]:
    """Two tuning cases, no landmark: does the spread stand clear of repeat noise?"""
    rows = []
    for case in ac.REPEAT_CASES:
        prepared = family._prepare(step1_root, case, root / f"work/check-{case}")
        spacing, diagonal = prepared["spacing"], prepared["diagonal"]
        images = (prepared["fixed_zyx"], prepared["moving_zyx"])
        runs = [
            ac.run_ensemble(family._method(), *images, spacing, diagonal, eb.OFFSETS_MM)
            for _ in range(2)
        ]
        row: dict[str, Any] = {"case": case, "reasons": [r["member_reasons"] for r in runs]}
        if all(r["complete"] for r in runs):
            gap = np.abs(runs[0]["sigma"] - runs[1]["sigma"])
            moved = np.linalg.norm(runs[0]["u_mean"] - runs[1]["u_mean"], axis=0)
            row.update(
                spread_median_mm=float(np.median(runs[0]["sigma"])),
                spread_p95_mm=float(np.quantile(runs[0]["sigma"], 0.95)),
                spread_repeat_gap_median_mm=float(np.median(gap)),
                mean_field_repeat_gap_median_mm=float(np.median(moved)),
            )
        rows.append(row)
    result = {"software": family._software(), "cases": rows}
    family._write(root / "check.json", result)
    return result


def largest_grid() -> tuple[str, list[int]]:
    """Largest held-out grid, from the image geometry in the earlier public records."""
    sizes = {}
    for case in heldout_cases():
        record = json.loads((step2.OLD_RECORDS / f"{COHORT}_{case}.json").read_text("utf-8"))
        sizes[case] = record["grid_geometry"]["size_xyz"]
    case = max(sizes, key=lambda c: int(np.prod(sizes[c])))
    return case, sizes[case]


def memory(root: Path) -> dict[str, Any]:
    import torch

    case, size = largest_grid()
    rng = np.random.default_rng(ac.SEED)
    fixed, moving = (rng.standard_normal(size[::-1]) for _ in range(2))
    result = ac.run_ensemble(family._method(), fixed, moving, SPACING, 1e4, eb.OFFSETS_MM[:2])
    row = {
        "largest_case": case,
        "grid_size_xyz": size,
        "complete": result["complete"],
        "graphics_peak_gb": round(torch.cuda.max_memory_reserved() / 2**30, 2),
        "graphics_total_gb": round(torch.cuda.get_device_properties(0).total_memory / 2**30, 2),
    }
    family._write(root / "memory.json", row)
    return row


def landmark_values(prepared: dict[str, Any], result: dict[str, Any]) -> dict[str, list[float]]:
    """Error and spread at the primary landmarks, through the scoring code's own function."""
    grid, loaded = prepared["grid"], prepared["loaded"]
    points = open_lung.source_to_grid(loaded["fixed_points"]["primary"], grid)
    inside = open_lung.landmarks_inside(points, grid)
    outcome = open_lung.landmark_outcomes(
        u_mean=result["u_mean"].astype(np.float64),
        sigma=result["sigma"].astype(np.float64),
        fixed_points_grid=points[inside],
        moving_points_source=loaded["moving_points"]["primary"][inside],
        grid=grid,
        translation_xyz=prepared["translation"],
    )
    return {k: [float(v) for v in outcome[k]] for k in ("error_mm", "spread_mm")}


def control(root: Path, step1_root: Path, out: Path) -> dict[str, Any]:
    """Planned ensemble against a blur-only one, tuning cases, forward only."""
    from truemargin import combined_ranker as cr

    commit = subprocess.run(
        ["git", "-C", str(HERE.parent), "describe", "--always", "--dirty"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if commit.endswith("-dirty"):
        raise SystemExit("commit the decision rule before running the control")
    rhos: dict[str, dict[str, float]] = {arm: {} for arm in ac.ARMS}
    rows = []
    for case in family.tuning_cases():
        prepared = family._prepare(step1_root, case, root / f"work/control-{case}")
        for arm in ac.ARMS:
            result = ac.run_ensemble(
                family._method(),
                prepared["fixed_zyx"],
                prepared["moving_zyx"],
                prepared["spacing"],
                prepared["diagonal"],
                eb.OFFSETS_MM,
                arm,
            )
            row: dict[str, Any] = {"case": case, "arm": arm, "reasons": result["member_reasons"]}
            if result["complete"]:
                values = landmark_values(prepared, result)
                error, spread = (np.asarray(values[k]) for k in ("error_mm", "spread_mm"))
                rho = float(cr.case_rho(error, spread))
                row.update(
                    values,
                    rho=rho if np.isfinite(rho) else None,
                    mean_error_mm=float(error.mean()),
                    median_spread_mm=float(np.median(result["sigma"])),
                )
                if np.isfinite(rho):
                    rhos[arm][case] = rho
            rows.append(row)
        print(f"CONTROL {case} done", flush=True)
    summary = {
        arm: {
            "cases": len(values),
            "median_rho": float(np.median(list(values.values()))),
            "median_rho_95": step2.interval(np.asarray(list(values.values()))),
            "positive_cases": sum(v > 0 for v in values.values()),
        }
        for arm, values in rhos.items()
    }
    result = {
        "plan": PLAN,
        "code": commit,
        "software": family._software(),
        "decision": ac.blur_decision(rhos),
        "arms": summary,
        "records": rows,
    }
    family._write(out, result)
    return result


def blur_secondary(folder: Path, planned: dict[str, float], expected: list[str]) -> dict[str, Any]:
    """Blur-only rho, and the planned ensemble's rho minus it, on the same cases."""
    from truemargin import combined_ranker as cr

    blur = {}
    for case in expected:
        record = json.loads((folder / f"{COHORT}_{case}.json").read_text("utf-8"))
        if record["complete"]:
            rho = cr.case_rho(np.asarray(record["error_mm"]), np.asarray(record["spread_mm"]))
            if np.isfinite(rho):
                blur[case] = float(rho)
    shared = [c for c in expected if c in blur and c in planned]
    out: dict[str, Any] = {"cases": len(blur), "left_out": [c for c in expected if c not in blur]}
    if blur:
        values = np.asarray(list(blur.values()))
        out.update(
            median_rho=float(np.median(values)),
            median_rho_95=step2.interval(values),
            positive_cases=int((values > 0).sum()),
            per_case=blur,
        )
    if shared:
        out["planned_minus_blur"] = step2.paired([planned[c] - blur[c] for c in shared])
    return out


def analyse(
    records: Path, old_records: Path, expected: list[str], blur: Path | None = None
) -> dict[str, Any]:
    step2.COHORT = COHORT
    step2.READINGS = tuple(open_abdomen.READINGS[COHORT])  # abdomen has one reading
    result = step2.analyse(records, old_records, expected)
    h1 = result["H1_disagreement_ranks_error"]
    h1["passed"] = bool(h1["passed"] and len(h1["not_assessable"]) <= ac.TEST_MAX_MISSING)
    h1["verdict"] = ac.verdict(h1)
    if h1["cases"] and h1["alpha"] != ac.TEST_ALPHA:
        raise RuntimeError("the shared test code uses another threshold than the plan")
    if blur is not None:
        planned = step2.disagreement_rhos(records, "primary", expected)
        result["blur_only_secondary"] = blur_secondary(blur, planned, expected)
    lung = json.loads(family.STEP1.read_text("utf-8"))[COHORT]["lung_setting_median_mm"]
    after = result.get("secondary", {}).get("median_case_mean_error_mm", {}).get("after")
    result.update(
        protocol=PLAN,
        ensemble="offset-and-resampling ensemble",
        setting=ac.TEST_SETTING.name,
        registration_label=ac.heldout_label(after, lung),
        evidence="re-used test landmarks, new registrations, method chosen on other patients",
    )
    return result


def analyze(root: Path, out: Path) -> dict[str, Any]:
    expected = heldout_cases()
    absent = [f"{c}-{s}" for c in expected for s in STEPS if not _output(root, s, c).exists()]
    if absent:
        raise SystemExit(f"not every job has reached its own end: {absent}")
    if out.exists():
        raise SystemExit(f"{out} exists; the tests are applied once")
    result = analyse(root / "cases", step2.OLD_RECORDS, expected, root / "blur")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("check", "memory", "control", "run", "one", "analyze"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--step1-root", type=Path)
    parser.add_argument("--step", choices=STEPS)
    parser.add_argument("--case")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.action == "analyze":
        if args.out is None:
            parser.error("--out is needed")
        print(json.dumps(analyze(root, args.out)["H1_disagreement_ranks_error"], indent=1))
        return 0
    if args.step1_root is None:
        parser.error("--step1-root is needed")
    step1_root = args.step1_root.resolve()
    if args.action == "check":
        print(json.dumps(check(root, step1_root), indent=1))
        return 0
    if args.action == "memory":
        print(json.dumps(memory(root), indent=1))
        return 0
    if args.action == "control":
        if args.out is None:
            parser.error("--out is needed")
        result = control(root, step1_root, args.out)
        print(json.dumps({k: result[k] for k in ("decision", "arms")}, indent=1))
        return 0
    if args.action == "run":
        return run(root, step1_root)
    if args.case not in heldout_cases():
        raise SystemExit(f"{args.case} is not a held-out abdomen case")
    family._require_merged()
    if args.step == "score":
        score(root, step1_root, args.case)
    elif args.step == "blur":
        blur_arm(root, step1_root, args.case)
    else:
        register(root, step1_root, args.case, args.step)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
