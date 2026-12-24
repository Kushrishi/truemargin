"""Run ``docs/abdomen_heldout_plan.md``: the ConvexAdam ensemble on held-out abdomen cases.

    python scripts/abdomen_heldout_test.py check --root ROOT --step1-root STEP1
    python scripts/abdomen_heldout_test.py run --root ROOT --step1-root STEP1
    python scripts/abdomen_heldout_test.py analyze --root ROOT --out OUT

``check`` uses two tuning cases, runs the ensemble twice and reads no landmark.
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

COHORT = "abd"
DIRECTIONS = ("forward", "reverse")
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
    for step, case in [(d, c) for c in cases for d in DIRECTIONS] + [("score", c) for c in cases]:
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


def analyse(records: Path, old_records: Path, expected: list[str]) -> dict[str, Any]:
    step2.COHORT = COHORT
    result = step2.analyse(records, old_records, expected)
    h1 = result["H1_disagreement_ranks_error"]
    h1["passed"] = bool(h1["passed"] and len(h1["not_assessable"]) <= ac.TEST_MAX_MISSING)
    h1["verdict"] = ac.verdict(h1)
    result.update(
        protocol=PLAN,
        setting=ac.TEST_SETTING.name,
        registration_label="better, not yet good",
        evidence="re-used test landmarks, new registrations, method chosen on other patients",
    )
    return result


def analyze(root: Path, out: Path) -> dict[str, Any]:
    expected = heldout_cases()
    steps = (*DIRECTIONS, "score")
    absent = [f"{c}-{s}" for c in expected for s in steps if not _output(root, s, c).exists()]
    if absent:
        raise SystemExit(f"not every job has reached its own end: {absent}")
    if out.exists():
        raise SystemExit(f"{out} exists; the tests are applied once")
    result = analyse(root / "cases", step2.OLD_RECORDS, expected)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("check", "run", "one", "analyze"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--step1-root", type=Path)
    parser.add_argument("--step", choices=(*DIRECTIONS, "score"))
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
    if args.action == "run":
        return run(root, step1_root)
    if args.case not in heldout_cases():
        raise SystemExit(f"{args.case} is not a held-out abdomen case")
    family._require_merged()
    if args.step == "score":
        score(root, step1_root, args.case)
    else:
        register(root, step1_root, args.case, args.step)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
