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

    python scripts/abdomen_good_local.py all --root ROOT [--jobs 3]
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import subprocess
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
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


def _launch(root: Path, step: str, case_id: str, setting: str | None = None) -> None:
    cohort, case = case_id.split(":")
    name = f"{cohort}_{case}" + (f"_{setting.replace('+', '-')}" if setting else "_masks")
    record = root / ("tune" if setting else "masks") / f"{name}.json"
    if record.exists():
        return
    command = [sys.executable, "-X", "faulthandler", __file__, "one", "--root", str(root)]
    command += ["--step", step, "--case", case_id] + (["--setting", setting] if setting else [])
    started = time.time()
    with (root / "logs" / f"{name}.log").open("w") as log:
        code = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT).returncode
    line = {
        "job": name,
        "exit": code,
        "record": record.exists(),
        "seconds": round(time.time() - started, 1),
        "ended": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    with (root / "logs/jobs.jsonl").open("a") as stream:
        stream.write(json.dumps(line) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("what", choices=("all", "one"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=3, help="Par0011 jobs at once (3 GB each)")
    parser.add_argument("--cases", help="comma-separated subset, for the two-case check")
    parser.add_argument("--step", choices=("masks", "tune"))
    parser.add_argument("--case")
    parser.add_argument("--setting")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.what == "one":
        one(root, args.step, *args.case.split(":"), args.setting)
        return 0
    from truemargin import abdomen_good as ag

    for folder in ("logs", "masks", "tune", "work"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    _check_zips(root)
    cases = json.loads(SPLIT.read_text("utf-8"))["tune"]
    if args.cases:
        wanted = args.cases.split(",")
        cases = [c for c in cases if c in wanted]
    for case_id in cases:
        _launch(root, "masks", case_id)
    # Par0049 needs up to 12 GB, so those run one at a time.
    for family, workers in (("par0011", args.jobs), ("par0049", 1)):
        with ThreadPoolExecutor(workers) as pool:
            for case_id in cases:
                for setting in ag.SETTINGS:
                    if setting.bspline == family:
                        pool.submit(_launch, root, "tune", case_id, setting.name)
    with (root / "logs/jobs.jsonl").open("a") as stream:
        stream.write(json.dumps({"job": "ALL", "ended": time.strftime("%Y-%m-%dT%H:%M:%S%z")}))
        stream.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
