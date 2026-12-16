"""Run the frozen combined-ranker test on DIR-Lab COPDgene on a private machine.

Protocol: ``docs/combined_ranker_protocol.md``. The packets never enter Git or
GitHub Actions. Usage, in order::

    export TRUEMARGIN_COPD_ARCHIVES=~/DIRLab/COPDgene
    python scripts/copd_study.py check            # sizes, hashes, member names only
    python scripts/copd_study.py run --work ~/copd_work --jobs 2
    python scripts/copd_study.py analyze --work ~/copd_work --terms terms.txt \\
        --out results/combined_ranker

``check`` reads no member content. ``run`` is the first step that opens a
member; it writes the time it starts doing so. It registers each case forward
and in reverse with the unchanged elastix ensemble of the DIR-Lab 4DCT study
(``open_lung_elastix_case.py register``), then scores it (``... score``).
Finished steps are skipped, so a stopped run can be restarted. A step that
fails is recorded, not retried with other settings. ``analyze`` writes
``copdgene.json`` (the frozen combined-ranker test, plus the unchanged ranking
analysis and registration error as context) and ``copdgene_RUN.json``. Its
output holds no image data and no landmark coordinates.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from truemargin import dirlab_copd as dc

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
PROTOCOL = "docs/combined_ranker_protocol.md"


def _module(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _archives() -> Path:
    value = os.environ.get("TRUEMARGIN_COPD_ARCHIVES")
    if not value:
        raise SystemExit("set TRUEMARGIN_COPD_ARCHIVES to the folder of copdN.zip files")
    return Path(value).expanduser()


def check() -> dict[str, Any]:
    """Sizes and hashes of the packets, and member names and sizes; no member is opened."""
    archives = _archives()
    out: dict[str, Any] = {}
    for case in dc.CASES:
        entry: dict[str, Any] = {}
        try:
            entry["sha256"] = dc.verify_archive(archives, case)
            with ZipFile(dc.archive_path(archives, case)) as archive:
                infos = [(i.filename, i.file_size) for i in archive.infolist()]
            entry["members"] = dc.select_members(case, infos)
            entry["status"] = "ok"
        except (OSError, ValueError) as exc:
            entry["status"] = f"excluded: {exc}"
        out[case] = entry
        print(case, entry["status"], entry.get("members", ""), flush=True)
    return out


def _step(cmd: list[str], log: Path) -> int:
    with log.open("a", encoding="utf-8") as handle:
        handle.write(f"\n$ {' '.join(cmd)}\n")
        handle.flush()
        return subprocess.call(cmd, stdout=handle, stderr=subprocess.STDOUT, cwd=ROOT)


def _case_cmd(action: str, case: str, work: Path, extra: list[str]) -> list[str]:
    return [
        sys.executable,
        str(SCRIPTS / "open_lung_elastix_case.py"),
        action,
        "--cohort",
        dc.COHORT,
        "--case",
        case,
        *extra,
    ]


def run(work: Path, jobs: int, cases: tuple[str, ...]) -> None:
    for sub in ("fields", "records", "logs", "tmp"):
        (work / sub).mkdir(parents=True, exist_ok=True)
    status = check()
    usable = tuple(c for c in cases if status[c]["status"] == "ok")
    (work / "CHECK.json").write_text(json.dumps(status, indent=1) + "\n", encoding="utf-8")
    unsealed = work / "UNSEALED.json"
    if not unsealed.exists():
        stamp = {"first_member_read_utc": dt.datetime.now(dt.UTC).isoformat()}
        unsealed.write_text(json.dumps(stamp) + "\n", encoding="utf-8")

    def register(task: tuple[str, str]) -> tuple[str, str, int]:
        case, direction = task
        if (work / "fields" / f"{dc.COHORT}_{case}_{direction}.json").exists():
            return case, direction, 0
        extra = [
            "--direction",
            direction,
            "--out",
            str(work / "fields"),
            "--workdir",
            str(work / "tmp" / f"{case}-{direction}"),
        ]
        cmd = _case_cmd("register", case, work, extra)
        return case, direction, _step(cmd, work / "logs" / f"{case}-{direction}.log")

    tasks = [(c, d) for c in usable for d in ("forward", "reverse")]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for case, direction, code in pool.map(register, tasks):
            print(f"register {case} {direction} exit={code}", flush=True)
    for case in usable:
        if (work / "records" / f"{dc.COHORT}_{case}.json").exists():
            continue
        extra = [
            "--fields",
            str(work / "fields"),
            "--out",
            str(work / "records"),
            "--workdir",
            str(work / "tmp" / f"{case}-score"),
        ]
        code = _step(_case_cmd("score", case, work, extra), work / "logs" / f"{case}-score.log")
        print(f"score {case} exit={code}", flush=True)
    shutil.rmtree(work / "tmp", ignore_errors=True)


def analyze(work: Path, out: Path, terms: Path) -> None:
    if not terms.exists() or not terms.read_text(encoding="utf-8").strip():
        raise SystemExit("record the DIR-Lab use terms in a text file first (--terms)")
    records = work / "set" / "cases"
    shutil.rmtree(records.parent, ignore_errors=True)
    records.mkdir(parents=True)
    for path in sorted((work / "records").glob(f"{dc.COHORT}_*.json")):
        shutil.copy(path, records / path.name)
    ranker = _module("combined_ranker")
    result = ranker.evaluate(ranker.load_cases(records, f"{dc.COHORT}_*.json"))
    result["protocol"] = PROTOCOL
    result["context_ranking"] = _module("open_lung_analyze").analyse(
        records, {dc.COHORT: dc.CASES}, PROTOCOL
    )
    tre_mod = _module("open_lung_tre_summary")
    kept, missing = tre_mod.case_means(str(records.parent), dc.COHORT)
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
    check_path = work / "CHECK.json"
    result["excluded"] = {
        c: v["status"]
        for c, v in (json.loads(check_path.read_text()) if check_path.exists() else {}).items()
        if v["status"] != "ok"
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "copdgene.json").write_text(
        json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    unsealed = work / "UNSEALED.json"
    run_record = {
        "protocol": PROTOCOL,
        "source_sha": subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT
        ).stdout.strip(),
        "archives_sha256": dc.ARCHIVE_SHA256,
        "use_terms": terms.read_text(encoding="utf-8").strip(),
        "use_terms_sha256": hashlib.sha256(terms.read_bytes()).hexdigest(),
        **(json.loads(unsealed.read_text(encoding="utf-8")) if unsealed.exists() else {}),
    }
    (out / "copdgene_RUN.json").write_text(json.dumps(run_record, indent=2) + "\n", "utf-8")
    verdict = result.get("combined_minus_ice", {}).get("verdict")
    print(f"COPD_TEST cases={result['cases']} primary={verdict} wrote {out}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check")
    r = sub.add_parser("run")
    r.add_argument("--work", type=Path, required=True)
    r.add_argument("--jobs", type=int, default=2)
    r.add_argument("--cases", default="all", help="comma-separated copdN list, or 'all'")
    a = sub.add_parser("analyze")
    a.add_argument("--work", type=Path, required=True)
    a.add_argument("--terms", type=Path, required=True)
    a.add_argument("--out", type=Path, default=ROOT / "results" / "combined_ranker")
    args = parser.parse_args(argv)
    if args.action == "check":
        check()
    elif args.action == "run":
        cases = dc.CASES if args.cases == "all" else tuple(args.cases.split(","))
        unknown = [c for c in cases if c not in dc.CASES]
        if unknown:
            parser.error(f"unknown cases {unknown}")
        run(args.work, args.jobs, cases)
    else:
        analyze(args.work, args.out, args.terms)
    return 0


if __name__ == "__main__":
    sys.exit(main())
