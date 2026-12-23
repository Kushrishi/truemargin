"""Run steps 0 and 1 of the abdomen and liver plan on one Linux workstation.

Calls the frozen ``abdomen_good_study.py`` functions unchanged. This file changes
only how they run (see "Amendment 1" in the protocol):

* archive members are read from local copies of the two Zenodo zips, whose MD5
  must match the Zenodo record;
* elastix computes its metric in one thread (``UseMultiThreadingForMetrics``
  "false", all eight settings), because Par0011 crashes on Linux otherwise;
* test-half cases are refused for masks as well as for tuning;
* each job is its own process, so a crash costs one job. A crashed job leaves no
  record, and ``select`` counts a missing record as a failure.

    python scripts/abdomen_good_local.py all --root ROOT
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import time
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SPLIT = HERE.parent / "results/abdomen_good/split.json"
ZIPS = {
    "abd": ("abd_nifti_format.zip", "299cbbdff9d02a54a4b53fee4442ae40"),
    "liv": ("liv_Dataset.zip", "fd8edb8168bdd3d2962ded8a3964c769"),
}


def _study():
    spec = importlib.util.spec_from_file_location("study", HERE / "abdomen_good_study.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _check_zips(root: Path) -> None:
    for name, expected in ZIPS.values():
        digest = hashlib.md5(usedforsecurity=False)
        with (root / "data" / name).open("rb") as stream:
            while block := stream.read(1 << 24):
                digest.update(block)
        if digest.hexdigest() != expected:
            raise SystemExit(f"{name}: MD5 differs from the Zenodo record")


def _single_thread_metric() -> None:
    import itk

    original = itk.elastix_registration_method

    def wrapped(fixed, moving, parameter_object=None, **kwargs):
        for stage in range(parameter_object.GetNumberOfParameterMaps()):
            parameter_object.SetParameter(stage, "UseMultiThreadingForMetrics", "false")
        return original(fixed, moving, parameter_object=parameter_object, **kwargs)

    itk.elastix_registration_method = wrapped


def one(root: Path, step: str, cohort: str, case: str, setting: str | None) -> None:
    if f"{cohort}:{case}" not in json.loads(SPLIT.read_text("utf-8"))["tune"]:
        raise SystemExit("steps 0 and 1 run on tuning-half cases only")
    study = _study()

    def local_member(_url: str, name: str, attempts: int = 1) -> bytes:
        with zipfile.ZipFile(root / "data" / ZIPS[cohort][0]) as archive:
            return archive.read(name)

    study.RUNNER._zip_member = local_member
    if step == "masks":
        study.masks(cohort, case, root / f"work/masks-{cohort}-{case}", root / "masks")
    else:
        assert setting is not None
        _single_thread_metric()
        work = root / f"work/{cohort}-{case}-{setting}"
        study.tune(setting, cohort, case, root / "masks", work, root / "tune")


def _record(root: Path, case_id: str, setting: str | None) -> tuple[str, Path]:
    cohort, case = case_id.split(":")
    name = f"{cohort}_{case}" + (f"_{setting.replace('+', '-')}" if setting else "_masks")
    return name, root / ("tune" if setting else "masks") / f"{name}.json"


def _start(root: Path, step: str, case_id: str, setting: str | None = None) -> dict:
    name, record = _record(root, case_id, setting)
    command = [sys.executable, "-X", "faulthandler", __file__, "one", "--root", str(root)]
    command += ["--step", step, "--case", case_id] + (["--setting", setting] if setting else [])
    with (root / "logs" / f"{name}.log").open("w") as log:
        process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
    return {"name": name, "record": record, "process": process, "started": time.time()}


def _finish(root: Path, job: dict, status: int, peak_kb: int) -> None:
    job["process"].returncode = os.waitstatus_to_exitcode(status)
    line = {
        "job": job["name"],
        "exit": job["process"].returncode,
        "record": job["record"].exists(),
        "peak_gb": round(peak_kb / 2**20, 1),
        "seconds": round(time.time() - job["started"], 1),
        "ended": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    with (root / "logs/jobs.jsonl").open("a") as stream:
        stream.write(json.dumps(line) + "\n")


def _run(root: Path, step: str, jobs: list[tuple[str, str | None, float]], limit_gb: float) -> None:
    """Run jobs, largest that fits first, keeping estimated memory under the limit."""
    waiting = [j for j in jobs if not _record(root, j[0], j[1])[1].exists()]
    waiting.sort(key=lambda j: (j[2] > limit_gb, -j[2]))  # jobs that must run alone go last
    running: dict[int, tuple[dict, float]] = {}
    while waiting or running:
        used = sum(gb for _, gb in running.values())
        for item in list(waiting):
            fits = used + item[2] <= limit_gb and len(running) < 6
            if fits or not running:
                job = _start(root, step, item[0], item[1])
                running[job["process"].pid] = (job, item[2])
                waiting.remove(item)
                used += item[2]
        pid, status, usage = os.wait4(-1, 0)
        _finish(root, running.pop(pid)[0], status, usage.ru_maxrss)


def _estimate_gb(setting, voxels_m: float) -> float:
    """Peak memory (GiB): a line above the peaks of the first 172 jobs on this machine."""
    if setting.mask:
        return 0.42 * voxels_m + 2.4
    return 1.2 * voxels_m + 2.3 if setting.bspline == "par0049" else voxels_m + 2.7


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("all", "one"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--limit-gb", type=float, default=21.5, help="memory shared by jobs")
    parser.add_argument("--max-gb", type=float, default=22.5, help="skip jobs that need more")
    parser.add_argument("--cases", help="comma-separated subset, for the two-case check")
    parser.add_argument("--step", choices=("masks", "tune"))
    parser.add_argument("--case")
    parser.add_argument("--setting")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.what == "one":
        one(root, args.step, *args.case.split(":"), args.setting)
        return 0
    import numpy as np

    from truemargin import abdomen_good as ag

    for folder in ("logs", "masks", "tune", "work"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    _check_zips(root)
    cases = json.loads(SPLIT.read_text("utf-8"))["tune"]
    if args.cases:
        wanted = args.cases.split(",")
        cases = [c for c in cases if c in wanted]
    _run(root, "masks", [(c, None, args.limit_gb) for c in cases], args.limit_gb)
    jobs, too_big = [], []
    for case_id in cases:
        meta = json.loads(_record(root, case_id, None)[1].read_text("utf-8"))
        voxels_m = float(np.prod(meta["grid_size_xyz"])) / 1e6
        for setting in ag.SETTINGS:
            need = _estimate_gb(setting, voxels_m)
            (jobs if need <= args.max_gb else too_big).append((case_id, setting.name, need))
    # Cheaper Par0011 and Par0049 jobs fill the memory left beside the large ones.
    _run(root, "tune", jobs, args.limit_gb)
    left = [_record(root, c, s)[0] for c, s, _ in too_big if not _record(root, c, s)[1].exists()]
    (root / "NEEDS_MORE_MEMORY.json").write_text(json.dumps(left, indent=1) + "\n", "utf-8")
    with (root / "logs/jobs.jsonl").open("a") as stream:
        stream.write(json.dumps({"job": "ALL", "ended": time.strftime("%Y-%m-%dT%H:%M:%S%z")}))
        stream.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
