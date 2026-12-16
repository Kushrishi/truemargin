"""Run one arm of the size-matched equivariance test on one abdomen or liver case.

Usage::

    python scripts/size_matched_equivariance_case.py --arm offset50 --cohort abd \\
        --case case1 --weights Step_2_final.trch --out records

The protocol is ``docs/size_matched_equivariance_protocol.md``. The case is
prepared and scored exactly as in the abdomen and liver study
(``open_lung_run_case.py``), shifted to Hounsfield units and registered as in
the uniGradICON studies, forward direction only. ``translation50`` writes one
record to ``<out>/translation50/``; ``offset50`` writes ``<out>/offset50/`` and
the nested nine-member ensemble to ``<out>/offset9/``.
"""

from __future__ import annotations

import argparse
import copy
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
from truemargin import open_abdomen
from truemargin import size_matched as sm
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


def run(arm: str, cohort: str, case: str, register: Any, workdir: Path) -> dict[str, dict]:
    started = time.time()
    prepared = RUNNER.prepare_case(cohort, case, workdir)
    fill = prepared["record"]["fill_values"]
    shifts = {"fixed": ub.hu_shift(fill["fixed"]), "moving": ub.hu_shift(fill["moving"])}
    scratch = Path(tempfile.mkdtemp(prefix="size-matched-", dir=workdir))
    try:
        result = sm.run_arm(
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
    records: dict[str, dict] = {}
    for name, summary in result["ensembles"].items():
        members = sm.NESTED if name == "offset9" else sm.MEMBERS
        part = dict(prepared, record=copy.deepcopy(prepared["record"]))
        record = part["record"]
        record["backbone"] = {
            "name": f"unigradicon_size_matched_{name}_no_io",
            "weights_url": ub.WEIGHTS_URL,
            "weights_sha256": ub.WEIGHTS_SHA256,
            "arm": name,
            "members": members,
            "seed": sm.SEED,
            "hu_shift": shifts,
            "versions": UGI._versions(),
        }
        record["member_seconds"] = result["member_seconds"][:members]
        record["forward"] = {
            "complete": bool(summary["complete"]),
            "member_reasons": result["member_reasons"][:members],
            "member_mean_displacement_mm": result["member_mean_displacement_mm"][:members],
        }
        record["reverse"] = {
            "complete": False,
            "member_reasons": ["not_run_by_protocol"],
            "member_mean_displacement_mm": [],
        }
        if not summary["complete"]:
            record["status"] = "target_incomplete"
        else:
            RUNNER.score_case(
                part,
                SimpleNamespace(complete=True, u_mean=summary["u_mean"], sigma=summary["sigma"]),
                SimpleNamespace(complete=False, u_mean=None, sigma=None),
            )
        record["seconds_total"] = round(time.time() - started, 1)
        records[name] = record
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--arm", choices=sm.ARMS, required=True)
    parser.add_argument("--cohort", choices=open_abdomen.COHORTS, required=True)
    parser.add_argument("--case", required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, default=Path("size_matched_work"))
    args = parser.parse_args(argv)
    if not RUNNER.case_allowed(args.cohort, args.case):
        parser.error(f"case {args.case!r} is not a {args.cohort} case")
    args.workdir.mkdir(parents=True, exist_ok=True)
    register = eq.network_forward(ub.load_network(args.weights))
    records = run(args.arm, args.cohort, args.case, register, args.workdir)
    for name, record in records.items():
        folder = args.out / name
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{args.cohort}_{args.case}.json"
        path.write_text(json.dumps(record, sort_keys=True, allow_nan=False) + "\n", "utf-8")
        print(f"SIZE_MATCHED_CASE ensemble={name} status={record['status']} path={path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
