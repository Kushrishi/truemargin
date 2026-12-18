"""Compare the single-pair round trip with the nine-member ensemble signals.

Usage::

    python scripts/round_trip_pair_compare.py \\
        --pairs results/round_trip_pair/cases --out results/round_trip_pair/compare.json

Protocol: ``docs/round_trip_pair_protocol.md`` (H1 primary, H2, H3, context).
Ensemble values come from ``results/open_lung_elastix/cases``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import open_lung

ROOT = Path(__file__).resolve().parents[1]
ENSEMBLE = ROOT / "results" / "open_lung_elastix" / "cases"
SUMMARY = ROOT / "results" / "open_lung_elastix" / "summary.json"
MARGIN = 0.10
MAX_NOT_REPRODUCED = 3


def _array(values: list[Any]) -> np.ndarray:
    return np.asarray([np.nan if v is None else v for v in values], dtype=np.float64)


def rho(signal: np.ndarray, error: np.ndarray) -> dict[str, Any]:
    keep = np.isfinite(signal) & np.isfinite(error)
    return open_lung.case_metrics(error[keep], signal[keep])


def verdict(low: float, high: float, margin: float = MARGIN) -> str:
    if low > 0:
        return "non_inferior_and_better"
    if low > -margin:
        return "non_inferior"
    if high < -margin:
        return "worse"
    return "inconclusive"


def case_values(pair: dict[str, Any], ens: dict[str, Any]) -> dict[str, Any]:
    p = pair["readings"]["primary"]["values"]
    e = ens["readings"]["primary"]["values"]
    ice_pair, error_pair = _array(p["ice_mm"]), _array(p["error_mm"])
    spread, ice_mean, error_mean = (
        _array(e["spread_mm"]),
        _array(e["ice_mm"]),
        _array(e["error_mm"]),
    )
    out = {
        "pair_vs_own_error": rho(ice_pair, error_pair),
        "pair_vs_mean_error": rho(ice_pair, error_mean),
        "spread_vs_mean_error": rho(spread, error_mean),
        "ice_mean_vs_mean_error": rho(ice_mean, error_mean),
        "mean_error_pair_mm": float(np.nanmean(error_pair)),
        "mean_error_ensemble_mm": float(np.nanmean(error_mean)),
    }
    return out


def paired(cases: dict[str, dict[str, Any]], first: str, second: str) -> dict[str, Any]:
    ids = [
        c
        for c, v in sorted(cases.items())
        if v[first]["rho"] is not None and v[second]["rho"] is not None
    ]
    diff = np.asarray([cases[c][first]["rho"] - cases[c][second]["rho"] for c in ids])
    low, high = open_lung.bootstrap_median_interval(diff)
    from scipy.stats import binomtest

    better = int(np.sum(diff > 0))
    worse = int(np.sum(diff < 0))
    return {
        "cases": len(ids),
        "median_difference": float(np.median(diff)),
        "median_difference_95": [low, high],
        "first_better_cases": better,
        "sign_test_two_sided_p": (
            float(binomtest(better, better + worse).pvalue) if better + worse else None
        ),
        "verdict": verdict(low, high),
    }


def compare(pairs_dir: Path) -> dict[str, Any]:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))["cohorts"]["ldq"]["primary"]
    frozen = sorted(c for c, v in summary["cases"].items() if v.get("status") == "complete")
    cases: dict[str, Any] = {}
    excluded: dict[str, str] = {}
    for case in frozen:
        path = pairs_dir / f"ldq_{case}.json"
        if not path.exists():
            excluded[case] = "missing_record"
            continue
        pair = json.loads(path.read_text(encoding="utf-8"))
        if pair.get("status") != "complete":
            excluded[case] = pair.get("status", "unknown")
            continue
        ens = json.loads((ENSEMBLE / f"ldq_{case}.json").read_text(encoding="utf-8"))
        values = case_values(pair, ens)
        recorded = summary["cases"][case]["signals"]["spread"]["rho"]
        if abs(values["spread_vs_mean_error"]["rho"] - recorded) > 1e-9:
            raise RuntimeError(f"{case}: recomputed disagreement rho differs from the summary")
        cases[case] = values
    not_reproduced = sum(1 for v in excluded.values() if v == "not_reproduced")
    result: dict[str, Any] = {
        "protocol": "docs/round_trip_pair_protocol.md",
        "margin": MARGIN,
        "frozen_cases": len(frozen),
        "assessable_cases": len(cases),
        "excluded": excluded,
        "status": (
            "no_verdict_not_reproduced" if not_reproduced > MAX_NOT_REPRODUCED else "complete"
        ),
        "median_rho": (
            {
                key: float(
                    np.median([v[key]["rho"] for v in cases.values() if v[key]["rho"] is not None])
                )
                for key in (
                    "pair_vs_own_error",
                    "pair_vs_mean_error",
                    "spread_vs_mean_error",
                    "ice_mean_vs_mean_error",
                )
            }
            if cases
            else {}
        ),
        "H1_pair_own_minus_spread": paired(cases, "pair_vs_own_error", "spread_vs_mean_error"),
        "H2_pair_mean_minus_spread": paired(cases, "pair_vs_mean_error", "spread_vs_mean_error"),
        "H3_pair_mean_minus_ice_mean": paired(
            cases, "pair_vs_mean_error", "ice_mean_vs_mean_error"
        ),
        "context": {
            "median_case_mean_error_pair_mm": float(
                np.median([v["mean_error_pair_mm"] for v in cases.values()])
            ),
            "median_case_mean_error_ensemble_mm": float(
                np.median([v["mean_error_ensemble_mm"] for v in cases.values()])
            ),
            "blind_spots_pair": int(
                sum(v["pair_vs_own_error"]["blind_spots"] for v in cases.values())
            ),
            "blind_spots_spread": int(
                sum(v["spread_vs_mean_error"]["blind_spots"] for v in cases.values())
            ),
        },
        "per_case": cases,
    }
    if result["status"] != "complete":
        for key in ("H1_pair_own_minus_spread", "H2_pair_mean_minus_spread"):
            result[key]["verdict"] = "no_verdict"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pairs", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    result = compare(args.pairs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    h1 = result["H1_pair_own_minus_spread"]
    print(
        f"ROUND_TRIP_PAIR H1 {h1['median_difference']:+.3f} "
        f"[{h1['median_difference_95'][0]:+.3f}, {h1['median_difference_95'][1]:+.3f}] "
        f"{h1['verdict']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
