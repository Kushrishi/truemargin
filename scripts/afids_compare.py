"""Frozen comparisons of the AFIDs round-trip test.

Usage::

    python scripts/afids_compare.py records --out results/afids_round_trip/compare.json

The protocol is ``docs/afids_round_trip_protocol.md``. The comparisons are the
BraTS-Reg study's (``bratsreg_compare.compare_reading``, unchanged), read with a
different primary: ``S2`` (round trip added to the published translation
ensemble minus that ensemble), both cohorts pooled. It passes only if its
interval is above zero. The registration gate compares ``translation9`` with the
identity field after prealignment.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("bratsreg_compare", SCRIPTS / "bratsreg_compare.py")
assert _spec is not None and _spec.loader is not None
BC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(BC)

READING = "physical"
PRIMARY = "S2"
COHORTS = ("LHSCPD", "SNSX")


def analyse(records: list[dict[str, Any]]) -> dict[str, Any]:
    pooled = BC.compare_reading(records, READING)
    cohorts = {
        c: BC.compare_reading([r for r in records if r.get("cohort") == c], READING)
        for c in COHORTS
    }
    gate = pooled["median_case_mean_error_mm"]
    usable = (
        gate["translation9"] is not None
        and gate["identity"] is not None
        and gate["translation9"] < gate["identity"]
    )
    primary = pooled["ranking"][PRIMARY]
    if primary.get("status") != "complete":
        verdict = "not_assessable"
    else:
        verdict = {
            "second_better": "round_trip_helps",
            "first_better": "round_trip_hurts",
            "no_established_difference": "not_shown",
        }[primary["verdict"]]
    statuses: dict[str, int] = {}
    for r in records:
        statuses[r.get("status", "?")] = statuses.get(r.get("status", "?"), 0) + 1
    return {
        "protocol": "docs/afids_round_trip_protocol.md",
        "primary": "S2 tian9_combined minus tian9, pooled",
        "primary_verdict": verdict,
        "registration_usable": bool(usable),
        "verdicts_descriptive_only": not usable,
        "case_status_counts": statuses,
        "pooled": pooled,
        "cohorts": cohorts,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = analyse(BC.load(args.records))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("primary_verdict", "registration_usable")}))


if __name__ == "__main__":
    main()
