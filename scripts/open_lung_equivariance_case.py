"""Run one equivariance arm of the uniGradICON network on one open lung case.

Usage::

    python scripts/open_lung_equivariance_case.py --arm bspline --cohort ldq \\
        --case 101 --weights Step_2_final.trch --out records

The protocol is ``docs/open_lung_equivariance_protocol.md``. The case is
prepared, shifted to Hounsfield units and scored exactly as in the learned
study (``open_lung_unigradicon_case.py``); only the ensemble differs: 50
members whose moving images are perturbed by known transforms
(``truemargin.equivariance``). Only the forward direction is run, so the
record has no inverse-consistency values.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from truemargin import equivariance as eq
from truemargin import open_lung
from truemargin import unigradicon_backbone as ub

SCRIPTS = Path(__file__).resolve().parent


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


UGI = _load("open_lung_unigradicon_case")
RUNNER = UGI.RUNNER


def run(arm: str, cohort: str, case: str, register: Any, workdir: Path) -> dict[str, Any]:
    started = time.time()
    prepared = RUNNER.prepare_case(cohort, case, workdir)
    record = prepared["record"]
    fill = record["fill_values"]
    shifts = {"fixed": ub.hu_shift(fill["fixed"]), "moving": ub.hu_shift(fill["moving"])}
    record["backbone"] = {
        "name": f"unigradicon_equivariance_{arm}_no_io",
        "weights_url": ub.WEIGHTS_URL,
        "weights_sha256": ub.WEIGHTS_SHA256,
        "arm": arm,
        "members": eq.MEMBERS,
        "seed": eq.SEED,
        "hu_shift": shifts,
        "versions": UGI._versions(),
    }
    scratch = Path(tempfile.mkdtemp(prefix="equivariance-", dir=workdir))
    try:
        result = eq.run_arm(
            register,
            arm,
            prepared["fixed_zyx"] + shifts["fixed"],
            prepared["moving_zyx"] + shifts["moving"],
            spacing=prepared["spacing"],
            crop_diagonal_mm=prepared["diagonal"],
            scratch=scratch,
        )
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    record["member_seconds"] = result["member_seconds"]
    record["forward"] = {
        "complete": bool(result["complete"]),
        "member_reasons": result["member_reasons"],
        "member_mean_displacement_mm": result["member_mean_displacement_mm"],
    }
    record["reverse"] = {
        "complete": False,
        "member_reasons": ["not_run_by_protocol"],
        "member_mean_displacement_mm": [],
    }
    if not result["complete"]:
        record["status"] = "target_incomplete"
    else:
        RUNNER.score_case(
            prepared,
            SimpleNamespace(complete=True, u_mean=result["u_mean"], sigma=result["sigma"]),
            SimpleNamespace(complete=False, u_mean=None, sigma=None),
        )
    record["seconds_total"] = round(time.time() - started, 1)
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--arm", choices=eq.ARMS, required=True)
    parser.add_argument("--cohort", choices=("popi", "ldq"), required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, default=Path("open_lung_work"))
    args = parser.parse_args(argv)
    expected = open_lung.POPI_CASES if args.cohort == "popi" else open_lung.LDQ_CASES
    if args.case not in expected:
        parser.error(f"case {args.case!r} is not in the frozen {args.cohort} cohort")
    args.workdir.mkdir(parents=True, exist_ok=True)
    register = eq.network_forward(ub.load_network(args.weights))
    record = run(args.arm, args.cohort, args.case, register, args.workdir)
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{args.cohort}_{args.case}.json"
    path.write_text(json.dumps(record, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(f"OPEN_LUNG_EQUIVARIANCE_CASE arm={args.arm} status={record['status']} path={path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
