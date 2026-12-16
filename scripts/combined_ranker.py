"""Fit and test the spread plus ICE combined ranker.

Usage::

    python scripts/combined_ranker.py fit --out results/combined_ranker/fit.json
    python scripts/combined_ranker.py test --cases DIR --out OUT.json

The protocol is ``docs/combined_ranker_protocol.md``. ``fit`` chooses the
weight on the Lung-DIR-QA elastix records only and reports a leave-one-case-out
check there; it also prints the frozen weight on data already seen (POPI,
abdomen, liver), labelled as seen. ``test`` scores a folder of case records
that carry per-landmark error, spread and ICE on the primary reading: per-case
Spearman rho of the combined score, of ICE and of spread against error, and the
paired differences with the frozen case bootstrap.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import combined_ranker as cr
from truemargin import open_lung

ROOT = Path(__file__).resolve().parents[1]
LDQ = ROOT / "results" / "open_lung_elastix" / "cases"
SEEN = {
    "popi": (ROOT / "results" / "open_lung_elastix" / "cases", "popi_*.json"),
    "abd": (ROOT / "results" / "abdomen_liver_elastix" / "cases", "abd_*.json"),
    "liv": (ROOT / "results" / "abdomen_liver_elastix" / "cases", "liv_*.json"),
}


def _vector(values: dict[str, Any], key: str) -> np.ndarray:
    raw = values.get(key)
    if raw is None:
        return np.array([], dtype=np.float64)
    return np.asarray([np.nan if v is None else v for v in raw], dtype=np.float64)


def load_cases(
    directory: Path, pattern: str = "*.json", reading: str = "primary"
) -> dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]:
    """case label -> (error, spread, ICE) over landmarks with all three finite.
    Cases without ICE, incomplete cases and cases with fewer than four such
    landmarks are left out."""
    out: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]] = {}
    for path in sorted(directory.glob(pattern)):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("status") != "complete" or reading not in record.get("readings", {}):
            continue
        values = record["readings"][reading]["values"]
        e, s, i = (_vector(values, k) for k in ("error_mm", "spread_mm", "ice_mm"))
        if not (e.size and e.size == s.size == i.size):
            continue
        keep = np.isfinite(e) & np.isfinite(s) & np.isfinite(i)
        if int(keep.sum()) < 4:
            continue
        out[f"{record['cohort']}:{record['case']}"] = (e[keep], s[keep], i[keep])
    return out


def _paired(diff: list[float]) -> dict[str, Any]:
    from scipy.stats import binomtest

    array = np.asarray(diff, dtype=np.float64)
    better = int((array > 0).sum())
    nonzero = int((array != 0).sum())
    low, high = open_lung.bootstrap_median_interval(array)
    return {
        "cases": int(array.size),
        "median_difference": float(np.median(array)),
        "median_difference_95": [low, high],
        "combined_better_cases": better,
        "sign_test_two_sided_p": float(binomtest(better, nonzero, 0.5).pvalue) if nonzero else None,
        "verdict": (
            "combined_ranks_better"
            if low > 0
            else "combined_ranks_worse" if high < 0 else "no_established_difference"
        ),
    }


def evaluate(
    cases: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]], weight: float = cr.WEIGHT
) -> dict[str, Any]:
    if not cases:
        return {"cases": 0, "status": "not_assessable"}
    per_case: dict[str, dict[str, float]] = {}
    for label, (e, s, i) in cases.items():
        per_case[label] = {
            "combined_rho": cr.case_rho(e, cr.score(s, i, weight)),
            "ice_rho": cr.case_rho(e, i),
            "spread_rho": cr.case_rho(e, s),
            "landmarks": int(e.size),
        }
    rows = list(per_case.values())
    return {
        "status": "complete",
        "weight": weight,
        "cases": len(rows),
        "median_rho": {
            k: float(np.median([r[f"{k}_rho"] for r in rows]))
            for k in ("combined", "ice", "spread")
        },
        "combined_minus_ice": _paired([r["combined_rho"] - r["ice_rho"] for r in rows]),
        "combined_minus_spread": _paired([r["combined_rho"] - r["spread_rho"] for r in rows]),
        "per_case": per_case,
    }


def leave_one_case_out(cases: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]) -> dict:
    labels = sorted(cases)
    diff, weights = [], []
    for held in labels:
        w = cr.fit_weight([cases[k] for k in labels if k != held])
        e, s, i = cases[held]
        weights.append(w)
        diff.append(cr.case_rho(e, cr.score(s, i, w)) - cr.case_rho(e, i))
    return {"weights": weights, "combined_minus_ice": _paired(diff)}


def fit(out: Path) -> dict[str, Any]:
    ldq = load_cases(LDQ, "ldq_*.json")
    weight = cr.fit_weight(list(ldq.values()))
    result = {
        "protocol": "docs/combined_ranker_protocol.md",
        "fitted_on": "Lung-DIR-QA elastix records (results/open_lung_elastix/cases/ldq_*)",
        "weight": weight,
        "frozen_weight": cr.WEIGHT,
        "grid_median_rho": {
            str(w): float(
                np.median([cr.case_rho(e, cr.score(s, i, w)) for e, s, i in ldq.values()])
            )
            for w in cr.GRID
        },
        "ldq_in_sample": evaluate(ldq, weight),
        "ldq_leave_one_case_out": leave_one_case_out(ldq),
        "seen_data_not_evidence": {
            name: evaluate(load_cases(d, p), weight) for name, (d, p) in SEEN.items()
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)
    f = sub.add_parser("fit")
    f.add_argument("--out", type=Path, required=True)
    t = sub.add_parser("test")
    t.add_argument("--cases", type=Path, required=True)
    t.add_argument("--pattern", default="*.json")
    t.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.action == "fit":
        result = fit(args.out)
        print(f"COMBINED_RANKER_FIT weight={result['weight']} frozen={result['frozen_weight']}")
        return 0 if result["weight"] == result["frozen_weight"] else 1
    result = evaluate(load_cases(args.cases, args.pattern))
    result["protocol"] = "docs/combined_ranker_protocol.md"
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    verdict = result.get("combined_minus_ice", {}).get("verdict")
    print(f"COMBINED_RANKER_TEST cases={result['cases']} primary={verdict}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
