"""Frozen comparisons of the BraTS-Reg equal-cost study.

Usage::

    python scripts/bratsreg_compare.py records --qualify qualify.json \\
        --out results/bratsreg_equal_cost/compare.json

The protocol is ``docs/bratsreg_equal_cost_protocol.md``. Each comparison is
the median over cases of the per-case rho difference (second minus first),
its frozen case bootstrap 95% interval, the count of cases where the second is
better and a two-sided sign test. H1 is claimed only when its interval excludes
zero under the primary reading and every other admissible reading gives the same
verdict. The registration gate compares ``offset9`` with the identity field.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import open_lung

# (name, first, second): difference is second minus first.
COMPARISONS = (
    ("H1", "tian9", "tm9"),
    ("S1", "tian9", "tm9_spread"),
    ("S2", "tian9", "tian9_combined"),
    ("S3", "tian9_combined", "tm9"),
)
ACCURACY = (("offset9", "identity"), ("translation9", "identity"), ("offset9", "translation9"))


def load(directory: Path) -> list[dict[str, Any]]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(directory.glob("*.json"))]


def paired(diffs: list[float], better: int, lower_is_better: bool = False) -> dict[str, Any]:
    """Paired summary of ``second - first``; ``better`` counts cases where the second wins.

    Rho differences: positive favours the second. Error differences
    (``lower_is_better``): negative favours the second.
    """
    from scipy.stats import binomtest

    if not diffs:
        return {"status": "not_assessable", "cases": 0}
    low, high = open_lung.bootstrap_median_interval(np.asarray(diffs))
    nonzero = sum(1 for d in diffs if d != 0)
    return {
        "status": "complete",
        "cases": len(diffs),
        "median_difference": float(np.median(diffs)),
        "median_difference_95": [low, high],
        "second_better_cases": better,
        "sign_test_two_sided_p": float(binomtest(better, nonzero, 0.5).pvalue) if nonzero else None,
        "verdict": _verdict(low, high, lower_is_better),
    }


def _verdict(low: float, high: float, lower_is_better: bool) -> str:
    second_wins, first_wins = (high < 0, low > 0) if lower_is_better else (low > 0, high < 0)
    if second_wins:
        return "second_better"
    return "first_better" if first_wins else "no_established_difference"


def compare_reading(records: list[dict[str, Any]], reading: str) -> dict[str, Any]:
    complete = [
        r for r in records if r.get("status") == "complete" and reading in r.get("readings", {})
    ]
    out: dict[str, Any] = {"cases_complete": len(complete), "ranking": {}, "accuracy": {}}
    for name, a, b in COMPARISONS:
        diffs: list[float] = []
        better = 0
        undefined = []
        for r in complete:
            s = r["readings"][reading]["scores"]
            ra, rb = s[a]["rho"], s[b]["rho"]
            if ra is None or rb is None:
                undefined.append(r["case"])
                continue
            diffs.append(rb - ra)
            better += int(rb > ra)
        result = paired(diffs, better)
        result.update(first=a, second=b, undefined=undefined)
        if diffs:
            result["first_median_rho"] = float(
                np.median(
                    [
                        r["readings"][reading]["scores"][a]["rho"]
                        for r in complete
                        if r["case"] not in undefined
                    ]
                )
            )
            result["second_median_rho"] = float(
                np.median(
                    [
                        r["readings"][reading]["scores"][b]["rho"]
                        for r in complete
                        if r["case"] not in undefined
                    ]
                )
            )
        out["ranking"][name] = result
    for a, b in ACCURACY:
        diffs = []
        better = 0
        for r in complete:
            m = r["readings"][reading]["mean_error_mm"]
            if m.get(a) is None or m.get(b) is None:
                continue
            diffs.append(m[b] - m[a])
            better += int(m[b] < m[a])
        result = paired(diffs, better, lower_is_better=True)
        result.update(
            first=a, second=b, note="difference in case mean error, mm; second_better = lower error"
        )
        out["accuracy"][f"{b}_minus_{a}"] = result
    means = {
        k: [
            r["readings"][reading]["mean_error_mm"][k]
            for r in complete
            if r["readings"][reading]["mean_error_mm"].get(k) is not None
        ]
        for k in ("identity", "offset9", "translation9")
    }
    out["median_case_mean_error_mm"] = {
        k: (float(np.median(v)) if v else None) for k, v in means.items()
    }
    out["landmarks_per_case"] = [r["readings"][reading]["landmarks"] for r in complete]
    return out


def analyse(records: list[dict[str, Any]], qualify: dict[str, Any]) -> dict[str, Any]:
    readings = qualify["admissible"]
    primary = qualify["primary"]
    per = {reading: compare_reading(records, reading) for reading in readings}
    p = per[primary]
    gate = p["median_case_mean_error_mm"]
    usable = (
        gate["offset9"] is not None
        and gate["identity"] is not None
        and gate["offset9"] < gate["identity"]
    )
    h1 = p["ranking"]["H1"]
    agree = all(per[r]["ranking"]["H1"].get("verdict") == h1.get("verdict") for r in readings)
    if h1.get("status") != "complete":
        verdict = "not_assessable"
    elif h1["verdict"] == "no_established_difference" or not agree:
        verdict = "no_difference_shown"
    else:
        verdict = "truemargin_first" if h1["verdict"] == "second_better" else "tian_first"
    statuses: dict[str, int] = {}
    for r in records:
        statuses[r.get("status", "?")] = statuses.get(r.get("status", "?"), 0) + 1
    return {
        "protocol": "docs/bratsreg_equal_cost_protocol.md",
        "primary_reading": primary,
        "admissible_readings": readings,
        "case_status_counts": statuses,
        "registration_usable": bool(usable),
        "h1_readings_agree": bool(agree),
        "h1_verdict": verdict,
        "verdicts_descriptive_only": not usable,
        "readings": per,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", type=Path)
    parser.add_argument("--qualify", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = analyse(load(args.records), json.loads(args.qualify.read_text(encoding="utf-8")))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps({k: result[k] for k in ("h1_verdict", "registration_usable", "primary_reading")})
    )


if __name__ == "__main__":
    main()
