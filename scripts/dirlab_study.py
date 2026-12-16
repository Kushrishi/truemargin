"""Run the frozen DIR-Lab elastix study on a private machine.

Protocol: ``docs/dirlab_elastix_protocol.md`` (with Amendment 1). The packets
never enter Git or GitHub Actions. Usage, in order::

    export TRUEMARGIN_DIRLAB_ARCHIVES=~/Developer/DIRLab_Originals
    python scripts/dirlab_study.py check            # hashes + member names only
    python scripts/dirlab_study.py run --work ~/dirlab_work --jobs 2
    python scripts/dirlab_study.py analyze --work ~/dirlab_work \\
        --terms terms.txt --out results/dirlab_elastix

``check`` reads no member content. ``run`` is the first step that opens the
landmark members; it writes the time it starts doing so. It registers each
case forward and in reverse with the unchanged elastix ensemble
(``open_lung_elastix_case.py register``), then scores it (``... score``).
Finished steps are skipped, so a stopped run can be restarted. A step that
fails is recorded, not retried with other settings. ``analyze`` runs the frozen
analyses on the nine primary cases and, as a sensitivity check, on all ten. Its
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

from truemargin import dirlab_study as ds

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
LUNG = ROOT / "results" / "open_lung_elastix" / "cases"
CLOSURE_DEV = ROOT / "results" / "closure_test" / "development.json"
PROTOCOL = "docs/dirlab_elastix_protocol.md"
SHARPNESS_PROTOCOL = "docs/learned_vs_constant_protocol.md"
SETS = {"primary_9": ds.PRIMARY_CASES, "all_10": ds.CASES}


def _module(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _archives() -> Path:
    value = os.environ.get("TRUEMARGIN_DIRLAB_ARCHIVES")
    if not value:
        raise SystemExit("set TRUEMARGIN_DIRLAB_ARCHIVES to the folder of CaseNPack.zip files")
    return Path(value).expanduser()


def check() -> dict[str, Any]:
    archives = _archives()
    out: dict[str, Any] = {}
    for case in ds.CASES:
        sha = ds.verify_archive(archives, case)
        with ZipFile(ds.archive_path(archives, case)) as archive:
            names = archive.namelist()
        out[case] = {"sha256": sha, "landmark_members": ds.landmark_members(names)}
        print(case, "ok", out[case]["landmark_members"])
    return out


def _step(cmd: list[str], log: Path) -> int:
    with log.open("a", encoding="utf-8") as handle:
        handle.write(f"\n$ {' '.join(cmd)}\n")
        handle.flush()
        return subprocess.call(cmd, stdout=handle, stderr=subprocess.STDOUT, cwd=ROOT)


def _register(case: str, direction: str, work: Path) -> tuple[str, str, int]:
    fields = work / "fields"
    if (fields / f"{ds.COHORT}_{case}_{direction}.json").exists():
        return case, direction, 0
    cmd = [
        sys.executable,
        str(SCRIPTS / "open_lung_elastix_case.py"),
        "register",
        "--cohort",
        ds.COHORT,
        "--case",
        case,
        "--direction",
        direction,
        "--out",
        str(fields),
        "--workdir",
        str(work / "tmp" / f"{case}-{direction}"),
    ]
    return case, direction, _step(cmd, work / "logs" / f"{case}-{direction}.log")


def run(work: Path, jobs: int, cases: tuple[str, ...]) -> None:
    for sub in ("fields", "records", "logs", "tmp"):
        (work / sub).mkdir(parents=True, exist_ok=True)
    check()
    unsealed = work / "UNSEALED.json"
    if not unsealed.exists():  # the loader reads the landmark members from here on
        stamp = {"first_landmark_read_utc": dt.datetime.now(dt.UTC).isoformat()}
        unsealed.write_text(json.dumps(stamp) + "\n", encoding="utf-8")
    tasks = [(c, d) for c in cases for d in ("forward", "reverse")]
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        for case, direction, code in pool.map(lambda t: _register(*t, work), tasks):
            print(f"register {case} {direction} exit={code}", flush=True)
    for case in cases:
        if (work / "records" / f"{ds.COHORT}_{case}.json").exists():
            continue
        cmd = [
            sys.executable,
            str(SCRIPTS / "open_lung_elastix_case.py"),
            "score",
            "--cohort",
            ds.COHORT,
            "--case",
            case,
            "--fields",
            str(work / "fields"),
            "--out",
            str(work / "records"),
            "--workdir",
            str(work / "tmp" / f"{case}-score"),
        ]
        code = _step(cmd, work / "logs" / f"{case}-score.log")
        print(f"score {case} exit={code}", flush=True)
    shutil.rmtree(work / "tmp", ignore_errors=True)


def _set_dir(work: Path, name: str, cases: tuple[str, ...]) -> Path:
    target = work / "sets" / name / "cases"
    shutil.rmtree(target.parent, ignore_errors=True)
    target.mkdir(parents=True)
    for case in cases:
        source = work / "records" / f"{ds.COHORT}_{case}.json"
        if source.exists():
            shutil.copy(source, target / source.name)
    return target


def analyze_set(case_dir: Path, cases: tuple[str, ...]) -> dict[str, Any]:
    """The frozen analyses, called with the DIR-Lab cohort and nothing else changed."""
    readings = {ds.COHORT: ("primary",)}
    ranking = _module("open_lung_analyze").analyse(case_dir, {ds.COHORT: cases}, PROTOCOL)

    transfer_mod = _module("abdomen_liver_transfer")
    lung = transfer_mod._load(LUNG, "ldq")
    target = transfer_mod._load(case_dir, ds.COHORT)
    transfer: dict[str, Any] = {"fit_cohort": "ldq (elastix lung study, primary reading)"}
    for signal in transfer_mod.ALL_SIGNALS:
        lung_groups = transfer_mod.case_groups(lung, "primary", signal)
        groups = transfer_mod.case_groups(target, "primary", signal)
        block: dict[str, Any] = {"lung_cases": len(lung_groups), "cases": len(groups)}
        odd = {c: g for c, g in groups.items() if ds.case_number(c) % 2 == 1}
        even = {c: g for c, g in groups.items() if ds.case_number(c) % 2 == 0}
        for nominal in transfer_mod.NOMINAL:
            key = str(int(nominal * 100))
            threshold = transfer_mod.fit(lung_groups, nominal)
            rng = transfer_mod.np.random.default_rng(transfer_mod.SEED)
            block[key] = transfer_mod.evaluate(groups, threshold, rng) if groups else None
            if odd and even:
                rng = transfer_mod.np.random.default_rng(transfer_mod.SEED)
                block[f"in_domain_{key}"] = transfer_mod.evaluate(
                    even, transfer_mod.fit(odd, nominal), rng
                )
        transfer[signal] = block

    predictor = _module("error_predictor_v2")
    predictor.TARGET_READINGS = readings
    closure = _module("closure_test")
    closure.TARGET_READINGS = readings
    sharp = _module("learned_vs_constant")

    tre_mod = _module("open_lung_tre_summary")
    kept, missing = tre_mod.case_means(str(case_dir.parent), ds.COHORT)

    def aggregate(key: str) -> Any:
        return tre_mod.learn2reg_aggregate([v[key] for v in kept.values()]) if kept else None

    tre = {
        "cases": len(kept),
        "left_out": missing,
        "tre": aggregate("mean_tre_mm"),
        "initial_tre": aggregate("mean_initial_tre_mm"),
        "per_case": kept,
    }
    return {
        "cases": list(cases),
        "ranking": ranking,
        "radius_transfer": transfer,
        "error_predictor_v2": predictor.transfer(LUNG, case_dir),
        "closure_test": closure.test(CLOSURE_DEV, case_dir),
        "learned_vs_constant": sharp.run(case_dir, readings, SHARPNESS_PROTOCOL),
        "tre": tre,
    }


def analyze(work: Path, out: Path, terms: Path) -> None:
    if not terms.exists() or not terms.read_text(encoding="utf-8").strip():
        raise SystemExit("record the DIR-Lab use terms in a text file first (--terms)")
    out.mkdir(parents=True, exist_ok=True)
    for name, cases in SETS.items():
        result = analyze_set(_set_dir(work, name, cases), cases)
        (out / f"{name}.json").write_text(
            json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
        )
    unsealed = work / "UNSEALED.json"
    run_record = {
        "protocol": PROTOCOL,
        "source_sha": subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT
        ).stdout.strip(),
        "archives_sha256": ds.ARCHIVE_SHA256,
        "use_terms": terms.read_text(encoding="utf-8").strip(),
        "use_terms_sha256": hashlib.sha256(terms.read_bytes()).hexdigest(),
        **(json.loads(unsealed.read_text(encoding="utf-8")) if unsealed.exists() else {}),
    }
    (out / "RUN.json").write_text(json.dumps(run_record, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("check")
    r = sub.add_parser("run")
    r.add_argument("--work", type=Path, required=True)
    r.add_argument("--jobs", type=int, default=2)
    r.add_argument("--cases", default="all", help="comma-separated caseN list, or 'all'")
    a = sub.add_parser("analyze")
    a.add_argument("--work", type=Path, required=True)
    a.add_argument("--terms", type=Path, required=True)
    a.add_argument("--out", type=Path, default=ROOT / "results" / "dirlab_elastix")
    args = parser.parse_args(argv)
    if args.action == "check":
        check()
    elif args.action == "run":
        cases = ds.CASES if args.cases == "all" else tuple(args.cases.split(","))
        unknown = [c for c in cases if c not in ds.CASES]
        if unknown:
            parser.error(f"not DIR-Lab cases: {unknown}")
        run(args.work.expanduser(), args.jobs, cases)
    else:
        analyze(args.work.expanduser(), args.out, args.terms)
    return 0


if __name__ == "__main__":
    sys.exit(main())
