"""Where does a spread-based error bar beat a constant one?

Usage::

    python scripts/learned_vs_constant.py develop results/open_lung_elastix/cases \\
        --out results/learned_vs_constant/development.json
    python scripts/learned_vs_constant.py test --target results/abdomen_liver_elastix/cases \\
        --out results/learned_vs_constant/abdomen_liver.json

The protocol is ``docs/learned_vs_constant_protocol.md``. Calibration alone does
not separate a good error bar from a constant one (on Lung-DIR-QA a constant
bar's LECE was 1.26 and 1.31 mm, inside the published reference range). This
script asks the questions a constant bar cannot answer well, with every bar
conformalized to the same 90% coverage so that width is compared fairly:

* ranking: normalized AURC of the spread (a constant ranks at random, 1.0);
* sharpness: mean and 90th-percentile radius at matched coverage;
* tail coverage: coverage among the top fifth of landmarks by true error and
  by spread, within each case (primary: top fifth by true error);
* per-case coverage spread: how much coverage varies from case to case.

Primary: the per-case log ratio of mean radius, grouped over constant, with the
pooled leave-one-case-out coverage of the grouped bar no more than 0.02 below
the constant bar's. Calibration is the floor; sharpness is the claim.

Three bars, each calibrated leave-one-case-out inside the cohort being scored
(the held-out case never calibrates its own bar):

* ``constant``: one radius, the split-conformal 90% quantile of error;
* ``scaled``: radius ``q * spread``, q the conformal quantile of error / spread;
* ``grouped``: group-conditional conformal (Gibbs, Cherian and Candes 2023,
  arXiv 2305.12616; here the finite Mondrian case): landmarks are put in five
  groups by the within-case quintile of spread, and each group gets its own q.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import open_lung
from truemargin.scripting import require_records

LEVEL = 0.90
GROUPS = 5
TAIL = 0.20
COVERAGE_GUARD = 0.02
MIN_LANDMARKS = 10
SEED = 20261215
REPLICATES = 10000
BARS = ("constant", "scaled", "grouped")
TARGET_READINGS = {
    "abd": ("primary",),
    "liv": ("primary", "sensitivity_one_based", "sensitivity_z_one_based"),
}
LUNG_READINGS = {"ldq": ("primary",), "popi": ("primary",)}


def conformal_quantile(scores: np.ndarray, level: float = LEVEL) -> float:
    """Split-conformal quantile: the ceil((n + 1) level)-th smallest score."""
    s = np.sort(np.asarray(scores, float))
    k = math.ceil((len(s) + 1) * level)
    return float(s[min(k, len(s)) - 1])


def within_case_rank(values: np.ndarray) -> np.ndarray:
    """Percentile rank in [0, 1) within one case, ties averaged."""
    from scipy.stats import rankdata

    return (rankdata(values) - 1.0) / len(values)


def group_of(spread: np.ndarray) -> np.ndarray:
    return np.minimum((within_case_rank(spread) * GROUPS).astype(int), GROUPS - 1)


def naurc(signal: np.ndarray, error: np.ndarray) -> float:
    """Normalized AURC: 0 = oracle ranking, 1 = random ranking."""

    def aurc(order: np.ndarray) -> float:
        curve = np.cumsum(error[order]) / np.arange(1, len(error) + 1)
        return float(curve.mean())

    # Ties in the signal are broken by error descending (the pessimistic order),
    # so a constant signal scores no better than random.
    oracle = aurc(np.argsort(error, kind="stable"))
    worst_tie = np.lexsort((-error, signal))
    random = float(error.mean())
    if random - oracle <= 0:
        return float("nan")
    if np.ptp(signal) == 0:
        return 1.0
    return (aurc(worst_tie) - oracle) / (random - oracle)


def _values(record: dict[str, Any], reading: str):
    if record.get("status") != "complete" or reading not in record.get("readings", {}):
        return None
    v = record["readings"][reading]["values"]

    def arr(name: str) -> np.ndarray:
        return np.asarray([np.nan if x is None else x for x in v[name]], dtype=float)

    e, s = arr("error_mm"), arr("spread_mm")
    keep = np.isfinite(e) & np.isfinite(s) & (s > 0)
    if int(keep.sum()) < MIN_LANDMARKS:
        return None
    return e[keep], s[keep]


def radii(calib: list[tuple[np.ndarray, np.ndarray]], spread: np.ndarray) -> dict[str, np.ndarray]:
    """The three bars for one held-out case, calibrated on the other cases."""
    e = np.concatenate([c[0] for c in calib])
    s = np.concatenate([c[1] for c in calib])
    g = np.concatenate([group_of(c[1]) for c in calib])
    ratio = e / s
    q_group = np.array([conformal_quantile(ratio[g == k]) for k in range(GROUPS)])
    return {
        "constant": np.full(len(spread), conformal_quantile(e)),
        "scaled": conformal_quantile(ratio) * spread,
        "grouped": q_group[group_of(spread)] * spread,
    }


def case_metrics(error: np.ndarray, spread: np.ndarray, r: dict[str, np.ndarray]) -> dict:
    top_error = within_case_rank(error) >= 1.0 - TAIL
    top_spread = within_case_rank(spread) >= 1.0 - TAIL
    out: dict[str, Any] = {"landmarks": int(len(error)), "naurc_spread": naurc(spread, error)}
    for bar, radius in r.items():
        covered = error <= radius
        out[bar] = {
            "coverage": float(covered.mean()),
            "coverage_top_error": float(covered[top_error].mean()),
            "coverage_top_spread": float(covered[top_spread].mean()),
            "mean_radius_mm": float(radius.mean()),
            "p90_radius_mm": float(np.quantile(radius, 0.9)),
        }
    return out


def _median_ci(values: list[float]) -> dict[str, Any]:
    arr = np.asarray([v for v in values if np.isfinite(v)], float)
    if arr.size == 0:
        return {"cases": 0}
    return {
        "cases": int(arr.size),
        "median": float(np.median(arr)),
        "median_95": open_lung.bootstrap_median_interval(arr),
    }


def _verdict(ci: list[float], higher_is_better: bool = True) -> str:
    low, high = ci
    if low > 0:
        return "grouped_better" if higher_is_better else "grouped_worse"
    if high < 0:
        return "grouped_worse" if higher_is_better else "grouped_better"
    return "no_established_difference"


def _sd_difference(a: np.ndarray, b: np.ndarray) -> dict[str, Any]:
    """SD over cases of per-case coverage, grouped minus constant, case bootstrap."""
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(REPLICATES):
        i = rng.integers(0, len(a), len(a))
        draws.append(np.std(a[i], ddof=1) - np.std(b[i], ddof=1))
    low, high = (float(v) for v in np.quantile(draws, [0.025, 0.975]))
    return {
        "sd_grouped": float(np.std(a, ddof=1)),
        "sd_constant": float(np.std(b, ddof=1)),
        "difference": float(np.std(a, ddof=1) - np.std(b, ddof=1)),
        "difference_95": [low, high],
        "verdict": _verdict([low, high], higher_is_better=False),
    }


def score_cohort(data: dict[str, tuple[np.ndarray, np.ndarray]]) -> dict[str, Any]:
    cases = sorted(data)
    if len(cases) < 3:
        return {"cases": len(cases), "verdict": "not_assessable"}
    per_case = {}
    for c in cases:
        calib = [data[o] for o in cases if o != c]
        per_case[c] = case_metrics(*data[c], radii(calib, data[c][1]))

    def col(bar: str, key: str) -> np.ndarray:
        return np.array([per_case[c][bar][key] for c in cases])

    n = np.array([per_case[c]["landmarks"] for c in cases])
    pooled = {bar: float((col(bar, "coverage") * n).sum() / n.sum()) for bar in BARS}
    log_ratio = np.log(col("grouped", "mean_radius_mm") / col("constant", "mean_radius_mm"))
    primary = _median_ci(list(log_ratio))
    primary["median_ratio"] = float(np.exp(primary["median"]))
    primary["grouped_narrower_cases"] = int((log_ratio < 0).sum())
    guard = pooled["grouped"] >= pooled["constant"] - COVERAGE_GUARD
    primary["coverage_guard_met"] = bool(guard)
    narrower = primary["median_95"][1] < 0
    wider = primary["median_95"][0] > 0
    primary["verdict"] = (
        "grouped_sharper"
        if narrower and guard
        else "grouped_wider" if wider else "no_established_gain"
    )
    tail_diff = col("grouped", "coverage_top_error") - col("constant", "coverage_top_error")
    tail = _median_ci(list(tail_diff))
    tail["grouped_better_cases"] = int((tail_diff > 0).sum())
    tail["verdict"] = _verdict(tail["median_95"])
    summary: dict[str, Any] = {
        "cases": len(cases),
        "pooled_coverage": pooled,
        "primary_log_mean_radius_ratio_grouped_to_constant": primary,
        "top_error_coverage_grouped_minus_constant": tail,
        "ranking_naurc_spread": _median_ci([per_case[c]["naurc_spread"] for c in cases]),
        "bars": {},
        "paired": {},
        "per_case_coverage_spread": _sd_difference(
            col("grouped", "coverage"), col("constant", "coverage")
        ),
        "per_case": per_case,
    }
    for bar in BARS:
        summary["bars"][bar] = {
            key: _median_ci(list(col(bar, key)))
            for key in (
                "coverage",
                "coverage_top_error",
                "coverage_top_spread",
                "mean_radius_mm",
                "p90_radius_mm",
            )
        }
    for bar in ("scaled", "grouped"):
        top_spread = col(bar, "coverage_top_spread") - col("constant", "coverage_top_spread")
        mean_ratio = np.log(col(bar, "mean_radius_mm") / col("constant", "mean_radius_mm"))
        p90_ratio = np.log(col(bar, "p90_radius_mm") / col("constant", "p90_radius_mm"))
        entry = {
            "top_spread_coverage_minus_constant": _median_ci(list(top_spread)),
            "log_mean_radius_ratio_to_constant": _median_ci(list(mean_ratio)),
            "log_p90_radius_ratio_to_constant": _median_ci(list(p90_ratio)),
        }
        entry["top_spread_coverage_minus_constant"]["verdict"] = _verdict(
            entry["top_spread_coverage_minus_constant"]["median_95"]
        )
        for key in ("log_mean_radius_ratio_to_constant", "log_p90_radius_ratio_to_constant"):
            entry[key]["verdict"] = _verdict(entry[key]["median_95"], higher_is_better=False)
        summary["paired"][bar] = entry
    return summary


def run(case_dir: Path, readings: dict[str, tuple[str, ...]], protocol: str) -> dict[str, Any]:
    records = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(case_dir.glob("*.json"))]
    out: dict[str, Any] = {
        "protocol": protocol,
        "level": LEVEL,
        "groups": GROUPS,
        "tail": TAIL,
        "cohorts": {},
    }
    for cohort, names in readings.items():
        for reading in names:
            data = {}
            for record in records:
                if record.get("cohort") != cohort:
                    continue
                rows = _values(record, reading)
                if rows is not None:
                    data[record["case"]] = rows
            out["cohorts"][f"{cohort}:{reading}"] = score_cohort(data)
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
    t.add_argument("--target", type=Path, required=True)
    t.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    require_records(args.lung if args.action == "develop" else args.target)
    protocol = "docs/learned_vs_constant_protocol.md"
    if args.action == "develop":
        result = run(args.lung, LUNG_READINGS, protocol)
    else:
        result = run(args.target, TARGET_READINGS, protocol)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
