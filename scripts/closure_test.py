"""Baarda-style closure test: flag landmarks whose inverse-consistency error
is too large for the ensemble's own stated precision.

Usage::

    python scripts/closure_test.py develop results/open_lung_elastix/cases \\
        --out results/closure_test/development.json
    python scripts/closure_test.py test --lung results/closure_test/development.json \\
        --target results/abdomen_liver_elastix/cases --out results/closure_test/abdomen_liver.json

The protocol is ``docs/closure_test_protocol.md``. In a survey network, going
around a loop and back should close; Baarda (1968) tests each misclosure
against the precision the adjustment claims, at a fixed false-alarm rate. Here
the loop is forward then reverse registration: at a landmark, the
inverse-consistency error ``c`` is the misclosure, and the ensemble spread
``sigma`` (per-component RMS) is the claimed precision of each direction.
Taking both directions as equally precise and independent, each component of
``c`` has variance ``2 sigma^2``, so ``T = |c|^2 / (2 sigma^2)`` follows a
chi-square law with 3 degrees of freedom if the claim holds. A landmark is
flagged when ``T`` exceeds the 0.999 quantile (Baarda's alpha = 0.001). The
minimal detectable misclosure (internal reliability) is
``sigma * sqrt(2 lambda0)``, with ``lambda0`` the non-centrality that gives 80%
power at that alpha.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import open_lung
from truemargin.scripting import fail, require_records

ALPHA = 0.001
POWER = 0.80
DOF = 3
LARGE_MISS_MM = 5.0
SEED = 20261215
REPLICATES = 10000
MIN_GROUP = 5
TARGET_READINGS = {
    "abd": ("primary",),
    "liv": ("primary", "sensitivity_one_based", "sensitivity_z_one_based"),
}


def critical_value() -> float:
    from scipy.stats import chi2

    return float(chi2.ppf(1.0 - ALPHA, DOF))


def lambda0() -> float:
    from scipy.optimize import brentq
    from scipy.stats import ncx2

    crit = critical_value()
    return float(brentq(lambda lam: ncx2.cdf(crit, DOF, lam) - (1.0 - POWER), 1e-6, 500.0))


def statistic(ice_mm: np.ndarray, spread_mm: np.ndarray) -> np.ndarray:
    return np.asarray(ice_mm, float) ** 2 / (2.0 * np.asarray(spread_mm, float) ** 2)


def _values(record: dict[str, Any], reading: str):
    if record.get("status") != "complete" or reading not in record.get("readings", {}):
        return None
    v = record["readings"][reading]["values"]
    if v.get("ice_mm") is None:
        return None

    def arr(name: str) -> np.ndarray:
        return np.asarray([np.nan if x is None else x for x in v[name]], dtype=float)

    e, s, c = arr("error_mm"), arr("spread_mm"), arr("ice_mm")
    keep = np.isfinite(e) & np.isfinite(s) & np.isfinite(c) & (s > 0)
    if int(keep.sum()) < 2 * MIN_GROUP:
        return None
    return e[keep], s[keep], c[keep]


def case_result(
    error: np.ndarray, spread: np.ndarray, ice: np.ndarray, radius_factor: float
) -> dict[str, Any]:
    flagged = statistic(ice, spread) > critical_value()
    out: dict[str, Any] = {
        "landmarks": int(len(error)),
        "flagged_share": float(flagged.mean()),
        "mean_error_mm": float(error.mean()),
        "median_ice_mm": float(np.median(ice)),
        "median_minimal_detectable_misclosure_mm": float(
            np.median(spread * np.sqrt(2.0 * lambda0()))
        ),
        "log_ratio_median_error_flagged_unflagged": None,
        "coverage_difference_unflagged_minus_flagged": None,
    }
    if flagged.sum() >= MIN_GROUP and (~flagged).sum() >= MIN_GROUP:
        covered = error <= radius_factor * spread
        out["coverage_difference_unflagged_minus_flagged"] = float(
            covered[~flagged].mean() - covered[flagged].mean()
        )
        out["log_ratio_median_error_flagged_unflagged"] = float(
            np.log(np.median(error[flagged]) / np.median(error[~flagged]))
        )
    return out


def _spearman_ci(x: np.ndarray, y: np.ndarray) -> dict[str, Any]:
    from scipy.stats import spearmanr

    if len(x) < 4:
        return {"cases": int(len(x)), "rho": None, "rho_95": None, "verdict": "not_assessable"}
    rho = float(spearmanr(x, y).statistic)
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(REPLICATES):
        i = rng.integers(0, len(x), len(x))
        if np.ptp(x[i]) > 0 and np.ptp(y[i]) > 0:
            draws.append(spearmanr(x[i], y[i]).statistic)
    low, high = (float(v) for v in np.quantile(draws, [0.025, 0.975]))
    verdict = "positive" if low > 0 else "negative" if high < 0 else "no_established_association"
    return {"cases": int(len(x)), "rho": rho, "rho_95": [low, high], "verdict": verdict}


def _ratio_summary(values: list[float]) -> dict[str, Any]:
    if not values:
        return {"cases": 0, "verdict": "not_assessable"}
    interval = open_lung.bootstrap_median_interval(np.asarray(values))
    return {
        "cases": len(values),
        "median_log_ratio": float(np.median(values)),
        "median_95": interval,
        "median_ratio": float(np.exp(np.median(values))),
        "flagged_worse_cases": int(sum(v > 0 for v in values)),
        "verdict": (
            "flagged_worse"
            if interval[0] > 0
            else "flagged_better" if interval[1] < 0 else "no_established_difference"
        ),
    }


def youden_threshold(share: np.ndarray, large: np.ndarray) -> float | None:
    if large.all() or not large.any():
        return None
    best, best_j = None, -1.0
    for t in np.unique(share):
        flag = share >= t
        j = flag[large].mean() + (~flag[~large]).mean() - 1.0
        if j > best_j:
            best, best_j = float(t), j
    return best


def summarise(per_case: dict[str, Any], threshold: float | None) -> dict[str, Any]:
    cases = sorted(per_case)
    share = np.array([per_case[c]["flagged_share"] for c in cases])
    err = np.array([per_case[c]["mean_error_mm"] for c in cases])
    ice = np.array([per_case[c]["median_ice_mm"] for c in cases])
    ratios = [
        per_case[c]["log_ratio_median_error_flagged_unflagged"]
        for c in cases
        if per_case[c]["log_ratio_median_error_flagged_unflagged"] is not None
    ]
    coverage = [
        per_case[c]["coverage_difference_unflagged_minus_flagged"]
        for c in cases
        if per_case[c]["coverage_difference_unflagged_minus_flagged"] is not None
    ]
    large = err > LARGE_MISS_MM
    detection: dict[str, Any] = {"large_miss_cases": int(large.sum()), "threshold": threshold}
    if threshold is not None and large.any():
        flag = share >= threshold
        detection.update(
            detected=int((flag & large).sum()),
            false_flags=int((flag & ~large).sum()),
            sensitivity=float(flag[large].mean()),
            specificity=float((~flag[~large]).mean()) if (~large).any() else None,
        )
    return {
        "case_share_vs_mean_error": _spearman_ci(share, err),
        "comparator_case_median_ice_vs_mean_error": _spearman_ci(ice, err),
        "landmark_flagged_vs_unflagged": _ratio_summary(ratios),
        "error_bar_coverage_unflagged_minus_flagged": (
            {
                "cases": len(coverage),
                "median": float(np.median(coverage)),
                "median_95": open_lung.bootstrap_median_interval(np.asarray(coverage)),
            }
            if coverage
            else {"cases": 0}
        ),
        "large_miss_detection": detection,
        "median_flagged_share": float(np.median(share)) if len(share) else None,
        "cases": per_case,
    }


def develop(lung_dir: Path) -> dict[str, Any]:
    data = {}
    for path in sorted(lung_dir.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        rows = _values(record, "primary")
        if rows is not None:
            data[f"{record['cohort']}:{record['case']}"] = rows
    # Error bar: the pooled lung 90% quantile of error / spread, fixed here.
    factor = float(np.quantile(np.concatenate([e / s for e, s, _ in data.values()]), 0.9))
    per_case = {key: case_result(*rows, factor) for key, rows in data.items()}
    share = np.array([v["flagged_share"] for v in per_case.values()])
    large = np.array([v["mean_error_mm"] > LARGE_MISS_MM for v in per_case.values()])
    threshold = youden_threshold(share, large)
    return {
        "alpha": ALPHA,
        "power": POWER,
        "critical_value": critical_value(),
        "lambda0": lambda0(),
        "share_threshold": threshold,
        "radius_factor": factor,
        "lung": summarise(per_case, threshold),
    }


def test(development: Path, target_dir: Path) -> dict[str, Any]:
    dev = json.loads(development.read_text(encoding="utf-8"))
    threshold = dev["share_threshold"]
    factor = dev["radius_factor"]
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(target_dir.glob("*.json"))]
    out: dict[str, Any] = {
        "protocol": "docs/closure_test_protocol.md",
        "share_threshold_from_lung": threshold,
        "radius_factor_from_lung": factor,
        "cohorts": {},
    }
    for cohort, readings in TARGET_READINGS.items():
        for reading in readings:
            per_case = {}
            for record in records:
                if record.get("cohort") != cohort:
                    continue
                rows = _values(record, reading)
                if rows is not None:
                    per_case[record["case"]] = case_result(*rows, factor)
            out["cohorts"][f"{cohort}:{reading}"] = summarise(per_case, threshold)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)
    d = sub.add_parser("develop")
    d.add_argument("lung", type=Path)
    d.add_argument("--out", type=Path, required=True)
    t = sub.add_parser("test")
    t.add_argument("--lung", type=Path, required=True, help="development.json")
    t.add_argument("--target", type=Path, required=True)
    t.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    if args.action == "develop":
        require_records(args.lung)
    else:
        if not args.lung.is_file():
            fail(f"no such file: {args.lung}")
        require_records(args.target)
    result = develop(args.lung) if args.action == "develop" else test(args.lung, args.target)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
