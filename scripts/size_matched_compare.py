"""Paired comparisons of the size-matched equivariance test.

Usage::

    python scripts/size_matched_compare.py results/size_matched_equivariance \
        --out results/size_matched_equivariance/compare.json

``records`` holds one folder per ensemble (``translation50``, ``offset50``,
``offset9``) of per-case records. The comparisons are the ones fixed in
``docs/size_matched_equivariance_protocol.md``. For each pair, over the cases
complete in both ensembles, per-case Spearman rho of each ensemble's spread
against its own landmark error, and per-case mean error:

* ``primary``: abdomen and liver pooled, the primary landmark reading of each.
* ``pooled_liver_<reading>``: the same pool with liver under each sensitivity
  reading (abdomen stays on its primary reading).
* ``abd`` and ``liv_<reading>``: each cohort on its own.

Each comparison reports the median paired difference (second minus first), its
case-bootstrap 95% interval (the frozen bootstrap), the count of cases where the
second ensemble is better and a two-sided sign test. The verdict reads only the
interval.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import open_abdomen, open_lung

ENSEMBLES = ("translation50", "offset50", "offset9")
# (first, second): each difference is second minus first.
PAIRS = (
    ("offset50", "translation50"),
    ("offset9", "offset50"),
    ("offset9", "translation50"),
)
PRIMARY_PAIR = ("offset50", "translation50")
LIVER_READINGS = tuple(open_abdomen.READINGS["liv"])


def _records(directory: Path) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for path in sorted(directory.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        key = (record["cohort"], record["case"])
        if key in out:
            raise ValueError(f"duplicate record {key}")
        out[key] = record
    return out


def case_values(record: dict[str, Any], reading: str) -> tuple[float, float | None] | None:
    """(mean error, spread rho) of one case under one reading, or None."""
    if record.get("status") != "complete" or reading not in record.get("readings", {}):
        return None
    values = record["readings"][reading]["values"]
    error = np.asarray([np.nan if v is None else v for v in values["error_mm"]], dtype=float)
    spread = np.asarray([np.nan if v is None else v for v in values["spread_mm"]], dtype=float)
    if not np.isfinite(error).any():
        return None
    keep = np.isfinite(error) & np.isfinite(spread)
    rho = open_lung.case_metrics(error[keep], spread[keep])["rho"] if int(keep.sum()) >= 4 else None
    return float(np.mean(error[np.isfinite(error)])), rho


def _paired(differences: list[float], better: int, second: str) -> dict[str, Any]:
    from scipy.stats import binomtest

    if not differences:
        return {"status": "not_assessable", "cases": 0}
    nonzero = [d for d in differences if d != 0]
    return {
        "status": "complete",
        "cases": len(differences),
        "median_difference": float(np.median(differences)),
        "median_difference_95": open_lung.bootstrap_median_interval(np.asarray(differences)),
        f"{second}_better_cases": better,
        "sign_test_two_sided_p": (
            float(binomtest(better, len(nonzero), 0.5).pvalue) if nonzero else None
        ),
    }


def compare_pair(
    first: dict[tuple[str, str], dict[str, Any]],
    second: dict[tuple[str, str], dict[str, Any]],
    names: tuple[str, str],
    selection: list[tuple[str, str]],
) -> dict[str, Any]:
    """``selection`` lists (cohort, reading); cases come from the records."""
    a, b = names
    error_diff: list[float] = []
    rho_diff: list[float] = []
    error_better = rho_better = 0
    rho_a: list[float] = []
    rho_b: list[float] = []
    missing: list[str] = []
    undefined: list[str] = []
    for cohort, reading in selection:
        keys = sorted({k for k in (*first, *second) if k[0] == cohort})
        for key in keys:
            fa = first.get(key)
            sb = second.get(key)
            va = case_values(fa, reading) if fa is not None else None
            vb = case_values(sb, reading) if sb is not None else None
            label = f"{key[0]}:{key[1]}"
            if va is None or vb is None:
                missing.append(label)
                continue
            error_diff.append(vb[0] - va[0])
            error_better += int(vb[0] < va[0])
            if va[1] is None or vb[1] is None:
                undefined.append(label)
                continue
            rho_a.append(va[1])
            rho_b.append(vb[1])
            rho_diff.append(vb[1] - va[1])
            rho_better += int(vb[1] > va[1])
    ranking = _paired(rho_diff, rho_better, b)
    accuracy = _paired(error_diff, error_better, b)
    if ranking["status"] == "complete":
        low, high = ranking["median_difference_95"]
        ranking["verdict"] = (
            f"{b}_ranks_better"
            if low > 0
            else f"{a}_ranks_better" if high < 0 else "no_established_difference"
        )
        ranking[f"{a}_median_rho"] = float(np.median(rho_a))
        ranking[f"{b}_median_rho"] = float(np.median(rho_b))
    if accuracy["status"] == "complete":
        low, high = accuracy["median_difference_95"]
        accuracy["verdict"] = (
            f"{b}_more_accurate"
            if high < 0
            else f"{a}_more_accurate" if low > 0 else "no_established_difference"
        )
    return {
        "ranking_spread_rho": ranking,
        "accuracy_mean_error": accuracy,
        "not_paired": missing,
        "rho_undefined": undefined,
    }


def selections() -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {
        "primary": [("abd", "primary"), ("liv", "primary")],
    }
    for reading in LIVER_READINGS:
        if reading != "primary":
            out[f"pooled_liver_{reading}"] = [("abd", "primary"), ("liv", reading)]
    out["abd"] = [("abd", "primary")]
    for reading in LIVER_READINGS:
        out[f"liv_{reading}"] = [("liv", reading)]
    return out


def compare(records_dir: Path) -> dict[str, Any]:
    loaded = {
        name: _records(records_dir / name) for name in ENSEMBLES if (records_dir / name).is_dir()
    }
    out: dict[str, Any] = {"pairs": {}}
    for first, second in PAIRS:
        if first not in loaded or second not in loaded:
            continue
        key = f"{second}_minus_{first}"
        out["pairs"][key] = {
            name: compare_pair(loaded[first], loaded[second], (first, second), selection)
            for name, selection in selections().items()
        }
    primary_key = f"{PRIMARY_PAIR[1]}_minus_{PRIMARY_PAIR[0]}"
    if primary_key in out["pairs"]:
        part = out["pairs"][primary_key]
        verdicts = {
            name: part[name]["ranking_spread_rho"].get("verdict")
            for name in ("primary", *[n for n in part if n.startswith("pooled_liver_")])
        }
        primary = verdicts["primary"]
        out["primary_verdict"] = (
            primary
            if primary != "no_established_difference"
            and all(v == primary for v in verdicts.values())
            else "no_established_difference"
        )
        out["primary_verdict_readings"] = verdicts
    complete = {
        name: sorted(f"{c}:{k}" for (c, k), r in records.items() if r.get("status") == "complete")
        for name, records in loaded.items()
    }
    out["complete_cases"] = {name: len(v) for name, v in complete.items()}
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("records", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    result = compare(args.records)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"SIZE_MATCHED_COMPARE primary={result.get('primary_verdict')} "
        f"complete={result.get('complete_cases')}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
