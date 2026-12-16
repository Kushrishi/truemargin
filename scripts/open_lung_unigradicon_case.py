"""Run the uniGradICON offset ensemble on one open lung case and score it.

Usage::

    python scripts/open_lung_unigradicon_case.py --cohort popi --case bl \\
        --weights Step_2_final.trch --out results/open_lung_unigradicon/cases

The protocol is ``docs/open_lung_learned_protocol.md``. The case is downloaded
and put on the 2 mm grid by the unchanged ``prepare_case``; intensities are
shifted to Hounsfield units by the frozen rule in
``unigradicon_backbone.hu_shift``; nine network registrations give the forward
and reverse ensembles; ``score_case`` (unchanged) scores the landmarks.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import sys
import time
from importlib.metadata import version
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from truemargin import open_lung
from truemargin import unigradicon_backbone as ub

SCRIPTS = Path(__file__).resolve().parent


def _runner() -> Any:
    spec = importlib.util.spec_from_file_location(
        "open_lung_run_case", SCRIPTS / "open_lung_run_case.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


RUNNER = _runner()


def _versions() -> dict[str, str]:
    out = {}
    for name in ("unigradicon", "icon_registration", "torch", "itk"):
        try:
            out[name] = version(name)
        except Exception:  # pragma: no cover - metadata missing
            out[name] = "unknown"
    return out


def run(cohort: str, case: str, net: Any, workdir: Path) -> dict[str, Any]:
    started = time.time()
    prepared = RUNNER.prepare_case(cohort, case, workdir)
    record = prepared["record"]
    fill = record["fill_values"]
    shifts = {"fixed": ub.hu_shift(fill["fixed"]), "moving": ub.hu_shift(fill["moving"])}
    record["backbone"] = {
        "name": "unigradicon_offset_ensemble_no_io",
        "weights_url": ub.WEIGHTS_URL,
        "weights_sha256": ub.WEIGHTS_SHA256,
        "members": ub.MEMBERS,
        "offsets_mm": ub.OFFSETS_MM.tolist(),
        "hu_shift": shifts,
        "versions": _versions(),
    }
    forward, reverse, seconds = ub.run_unigradicon_ensemble(
        net,
        prepared["fixed_zyx"] + shifts["fixed"],
        prepared["moving_zyx"] + shifts["moving"],
        spacing=prepared["spacing"],
        crop_diagonal_mm=prepared["diagonal"],
    )
    record["member_seconds"] = seconds
    for name, part in (("forward", forward), ("reverse", reverse)):
        record[name] = {
            "complete": bool(part.complete),
            "member_reasons": list(part.member_reasons),
            "member_mean_displacement_mm": [
                float(v) if math.isfinite(v) else None for v in part.member_mean_displacement_mm
            ],
        }
    if not forward.complete:
        record["status"] = "target_incomplete"
    else:
        RUNNER.score_case(
            prepared,
            SimpleNamespace(complete=True, u_mean=forward.u_mean, sigma=forward.sigma),
            SimpleNamespace(complete=reverse.complete, u_mean=reverse.u_mean, sigma=None),
        )
    record["seconds_total"] = round(time.time() - started, 1)
    return record


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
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
    net = ub.load_network(args.weights)
    record = run(args.cohort, args.case, net, args.workdir)
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / f"{args.cohort}_{args.case}.json"
    path.write_text(json.dumps(record, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    print(f"OPEN_LUNG_UNIGRADICON_CASE status={record['status']} path={path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
