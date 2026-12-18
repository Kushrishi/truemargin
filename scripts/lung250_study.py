"""Run the fresh combined-score test on Lung250M-4B (protocol Part 2).

Protocol: ``docs/breathhold_elastix_protocol.md``. Usage, in order::

    python scripts/lung250_study.py images --root ~/lung250_test
    python scripts/lung250_study.py landmarks --root ~/lung250_test
    python scripts/lung250_study.py run --root ~/lung250_test --work ~/lung250_work --jobs 3
    python scripts/lung250_study.py analyze --work ~/lung250_work --root ~/lung250_test \\
        --out results/breathhold

``images`` fetches the 15 pairs' images and lung masks (no landmarks). ``landmarks``
refuses to run unless this checkout is clean and its commit is on ``origin/main``,
so the frozen code is merged before any landmark is read; it then downloads the
landmark file once, records its SHA-256 and runs the loader check, which stops the
study on a mismatch with the paper. ``run`` registers each pair forward (fixed
``_1``) and in reverse with the breath-hold setting and scores it; finished steps
are skipped and a failed step is recorded, not retried with other settings.
``analyze`` writes ``lung250.json`` (H1, H2, the two scan groups, context and the
secondary fixed review budget) and
``lung250_RUN.json``. Neither holds image data or landmark coordinates.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from truemargin import lung250 as lu
from truemargin import review_budget

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
PROTOCOL = "docs/breathhold_elastix_protocol.md"


def _module(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], capture_output=True, text=True, cwd=ROOT)


def code_is_merged() -> tuple[bool, str]:
    """The checkout is clean and its commit is on origin/main."""
    _git("fetch", "--quiet", "origin", "main")
    if _git("status", "--porcelain", "--untracked-files=no").stdout.strip():
        return False, "tracked files have local changes"
    head = _git("rev-parse", "HEAD").stdout.strip()
    if _git("merge-base", "--is-ancestor", head, "origin/main").returncode != 0:
        return False, f"commit {head} is not on origin/main"
    return True, head


def images(root: Path) -> None:
    hashes = lu.download_images(root)
    (root / "IMAGES_SHA256.json").write_text(json.dumps(hashes, indent=1) + "\n", "utf-8")
    print(f"LUNG250_IMAGES files={len(hashes)}")


def landmarks(root: Path) -> dict[str, Any]:
    merged, detail = code_is_merged()
    if not merged:
        raise SystemExit(f"refusing to fetch landmarks: {detail}")
    path = root / lu.LANDMARK_FILE
    first = not path.exists()
    stamp = {
        "source_sha": detail,
        "landmark_url": lu.LANDMARK_URL,
        "first_download_utc": dt.datetime.now(dt.UTC).isoformat() if first else None,
    }
    stamp["landmark_sha256"] = lu.download_landmarks(path)
    record = root / "LANDMARKS.json"
    if record.exists():
        old = json.loads(record.read_text("utf-8"))
        if old["landmark_sha256"] != stamp["landmark_sha256"]:
            raise SystemExit("landmark file changed since its first download")
        stamp = old
    record.write_text(json.dumps(stamp, indent=1) + "\n", "utf-8")
    check = lu.loader_check(lu.read_landmarks(path))
    (root / "LOADER_CHECK.json").write_text(json.dumps(check, indent=1) + "\n", "utf-8")
    print(f"LUNG250_LOADER_CHECK passed={check['passed']} {check['ours_mean_q25_q50_q75_mm']}")
    if not check["passed"]:
        raise SystemExit("loader check failed: the study stops here")
    return check


def _case_cmd(action: str, case: str, extra: list[str]) -> list[str]:
    script = str(SCRIPTS / "open_lung_elastix_case.py")
    return [sys.executable, script, action, "--cohort", lu.COHORT, "--case", case, *extra]


def _step(cmd: list[str], log: Path, root: Path) -> int:
    # This checkout's own package, not whichever copy the environment installed.
    path = os.pathsep.join(filter(None, [str(ROOT / "src"), os.environ.get("PYTHONPATH")]))
    env = {**os.environ, "TRUEMARGIN_LUNG250_ROOT": str(root), "PYTHONPATH": path}
    with log.open("a", encoding="utf-8") as handle:
        handle.write(f"\n$ {' '.join(cmd)}\n")
        handle.flush()
        return subprocess.call(cmd, stdout=handle, stderr=subprocess.STDOUT, cwd=ROOT, env=env)


def run(root: Path, work: Path, jobs: int, cases: tuple[str, ...]) -> None:
    check = root / "LOADER_CHECK.json"
    if not check.exists() or not json.loads(check.read_text("utf-8"))["passed"]:
        raise SystemExit("run the landmarks step first; it must pass")
    for sub in ("fields", "records", "logs", "tmp"):
        (work / sub).mkdir(parents=True, exist_ok=True)

    def register(task: tuple[str, str]) -> tuple[str, str, int]:
        case, direction = task
        if (work / "fields" / f"{lu.COHORT}_{case}_{direction}.json").exists():
            return case, direction, 0
        extra = ["--direction", direction, "--out", str(work / "fields")]
        extra += ["--workdir", str(work / "tmp" / f"{case}-{direction}")]
        log = work / "logs" / f"{case}-{direction}.log"
        return case, direction, _step(_case_cmd("register", case, extra), log, root)

    tasks = [(c, d) for c in cases for d in ("forward", "reverse")]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for case, direction, code in pool.map(register, tasks):
            print(f"register {case} {direction} exit={code}", flush=True)
    for case in cases:
        if (work / "records" / f"{lu.COHORT}_{case}.json").exists():
            continue
        extra = ["--fields", str(work / "fields"), "--out", str(work / "records")]
        extra += ["--workdir", str(work / "tmp" / f"{case}-score")]
        code = _step(_case_cmd("score", case, extra), work / "logs" / f"{case}-score.log", root)
        print(f"score {case} exit={code}", flush=True)
    shutil.rmtree(work / "tmp", ignore_errors=True)


def hypotheses(result: dict[str, Any]) -> dict[str, Any]:
    """H1: combined beats spread; H2: combined beats ICE (95% interval above 0)."""
    out = {}
    for name, key in (
        ("H1_combined_vs_spread", "combined_minus_spread"),
        ("H2_combined_vs_ice", "combined_minus_ice"),
    ):
        paired = result.get(key)
        out[name] = None if paired is None else bool(paired["median_difference_95"][0] > 0)
    return out


def analyze(work: Path, root: Path, out: Path) -> dict[str, Any]:
    records = work / "set" / "cases"
    shutil.rmtree(records.parent, ignore_errors=True)
    records.mkdir(parents=True)
    for path in sorted((work / "records").glob(f"{lu.COHORT}_*.json")):
        shutil.copy(path, records / path.name)
    ranker = _module("combined_ranker")
    cases = ranker.load_cases(records, f"{lu.COHORT}_*.json")
    result = ranker.evaluate(cases)
    result["protocol"] = PROTOCOL
    result["hypotheses"] = hypotheses(result)
    # Secondary, frozen before any error was computed (protocol amendment).
    result["review_budget"] = review_budget.evaluate(cases)
    result["groups"] = {
        name: ranker.evaluate({k: v for k, v in cases.items() if k.split(":")[1] in ids})
        for name, ids in lu.GROUPS.items()
    }
    tre_mod = _module("open_lung_tre_summary")
    kept, missing = tre_mod.case_means(str(records.parent), lu.COHORT)
    result["context_tre"] = {
        "cases": len(kept),
        "left_out": missing,
        "tre": (
            tre_mod.learn2reg_aggregate([v["mean_tre_mm"] for v in kept.values()]) if kept else None
        ),
        "initial_tre": (
            tre_mod.learn2reg_aggregate([v["mean_initial_tre_mm"] for v in kept.values()])
            if kept
            else None
        ),
    }
    result["missing_cases"] = sorted(set(lu.CASES) - {k.split(":")[1] for k in cases})
    out.mkdir(parents=True, exist_ok=True)
    (out / "lung250.json").write_text(
        json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n", "utf-8"
    )
    run_record = {
        "protocol": PROTOCOL,
        "source_sha": _git("rev-parse", "HEAD").stdout.strip(),
        **json.loads((root / "LANDMARKS.json").read_text("utf-8")),
        "loader_check": json.loads((root / "LOADER_CHECK.json").read_text("utf-8")),
        "images_sha256": json.loads((root / "IMAGES_SHA256.json").read_text("utf-8")),
    }
    (out / "lung250_RUN.json").write_text(json.dumps(run_record, indent=1) + "\n", "utf-8")
    print(f"LUNG250_TEST cases={result['cases']} {result['hypotheses']} wrote {out}")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("images", "landmarks", "run", "analyze"):
        p = sub.add_parser(name)
        p.add_argument("--root", type=Path, required=True)
        if name in ("run", "analyze"):
            p.add_argument("--work", type=Path, required=True)
        if name == "run":
            p.add_argument("--jobs", type=int, default=3)
            p.add_argument("--cases", default="all", help="comma-separated ids, or 'all'")
        if name == "analyze":
            p.add_argument("--out", type=Path, default=ROOT / "results" / "breathhold")
    args = parser.parse_args(argv)
    if args.action == "images":
        images(args.root)
    elif args.action == "landmarks":
        landmarks(args.root)
    elif args.action == "run":
        cases = lu.CASES if args.cases == "all" else tuple(args.cases.split(","))
        unknown = [c for c in cases if c not in lu.CASES]
        if unknown:
            parser.error(f"not in the frozen test set: {unknown}")
        run(args.root, args.work, args.jobs, cases)
    else:
        analyze(args.work, args.root, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
