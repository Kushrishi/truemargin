"""Error-radius width at matched 90% coverage (docs/radius_width_protocol.md).

    python scripts/radius_width_compare.py --out results/radius_width/lung.json

Reads stored records only: results/open_lung_elastix/cases and
results/ruggieri_head_to_head/sigma_h. Abdomen and liver are refused until the
abdomen registration study reports.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

from truemargin import ruggieri_sigma as rs
from truemargin.hierarchical_conformal import (
    hierarchical_conformal_threshold,
    ratio_nonconformity,
)

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "results/open_lung_elastix/cases"
SIGMA = ROOT / "results/ruggieri_head_to_head/sigma_h"
ARMS = ("spread", "sigma_h", "constant", "ice")
COVERAGE = 0.90
SEED = 20261222
RESAMPLES = 10_000
ALLOWED = ("ldq", "popi")
PAIRS = {
    "W1_spread_vs_constant": ("spread", "constant"),
    "W2_spread_vs_sigma_h": ("spread", "sigma_h"),
    "ice_vs_spread": ("ice", "spread"),
    "ice_vs_constant": ("ice", "constant"),
}


def load_cases(cohort: str, reading: str = "primary") -> list[dict]:
    if cohort not in ALLOWED:
        raise SystemExit(f"cohort {cohort} is not allowed by the protocol")
    cases = []
    for sig_path in sorted(SIGMA.glob(f"{cohort}_*.json")):
        rec_path = RECORDS / sig_path.name
        if not rec_path.exists():
            continue
        rec = json.loads(rec_path.read_text())
        sig = json.loads(sig_path.read_text())
        if rec.get("status") != "complete" or reading not in sig["sigma_h"]:
            continue
        v = rec["readings"][reading]["values"]
        if v.get("ice_mm") is None:
            continue

        def arr(raw):
            return np.array([np.nan if x is None else x for x in raw], dtype=float)

        d = {
            "error": arr(v["error_mm"]),
            "spread": arr(v["spread_mm"]),
            "ice": arr(v["ice_mm"]),
            "sigma_h": np.asarray(sig["sigma_h"][reading], dtype=float),
        }
        d["constant"] = np.ones_like(d["error"])
        keep = np.all(np.isfinite(np.stack(list(d.values()))), axis=0)
        if keep.sum() < 3:
            continue
        d = {k: x[keep] for k, x in d.items()}
        d["case"] = sig_path.stem
        cases.append(d)
    return cases


def matched_scale(cases: list[dict], arm: str, coverage: float = COVERAGE) -> float:
    """Smallest c with mean over cases of coverage(error <= c * signal) >= coverage."""
    ratios, weights = [], []
    for d in cases:
        r = ratio_nonconformity(d["error"], d[arm])
        ratios.append(r)
        weights.append(np.full(len(r), 1.0 / (len(r) * len(cases))))
    r = np.concatenate(ratios)
    w = np.concatenate(weights)
    order = np.argsort(r, kind="stable")
    cum = np.cumsum(w[order])
    idx = int(np.searchsorted(cum, coverage - 1e-12))
    return float(r[order][min(idx, len(r) - 1)])


def case_widths(cases: list[dict], arm: str, c: float) -> np.ndarray:
    return np.array([c * float(np.mean(d[arm])) for d in cases])


def matched(cases: list[dict]) -> dict:
    scales = {a: matched_scale(cases, a) for a in ARMS}
    widths = {a: case_widths(cases, a, scales[a]) for a in ARMS}
    cov = {
        a: float(
            np.mean([np.mean(ratio_nonconformity(d["error"], d[a]) <= scales[a]) for d in cases])
        )
        for a in ARMS
    }
    return {"scales": scales, "widths": widths, "coverage": cov}


def log_ratio(widths: dict, a: str, b: str) -> np.ndarray:
    with np.errstate(divide="ignore"):
        return np.log(widths[a]) - np.log(widths[b])


def bootstrap(cases: list[dict], resamples: int = RESAMPLES, seed: int = SEED) -> dict:
    rng = np.random.default_rng(seed)
    n = len(cases)
    draws = {k: np.empty(resamples) for k in PAIRS}
    for i in range(resamples):
        sample = [cases[j] for j in rng.integers(0, n, n)]
        m = matched(sample)
        for k, (a, b) in PAIRS.items():
            draws[k][i] = float(np.median(log_ratio(m["widths"], a, b)))
    return draws


def deployable(cases: list[dict]) -> dict:
    out = {}
    folds = rs.kfold_splits(len(cases))
    for arm in ARMS:
        cov = np.empty(len(cases))
        width = np.empty(len(cases))
        for test in folds:
            train = [cases[j] for j in range(len(cases)) if j not in set(test)]
            t = hierarchical_conformal_threshold(
                [ratio_nonconformity(d["error"], d[arm]) for d in train],
                nominal_coverage=COVERAGE,
            ).threshold
            for j in test:
                d = cases[j]
                radius = d[arm] * t if np.isfinite(t) else np.full(len(d[arm]), np.inf)
                cov[j] = float(np.mean(d["error"] <= radius))
                width[j] = float(np.mean(radius))
        med = float(np.median(width))
        out[arm] = {
            "mean_case_coverage": float(np.mean(cov)),
            # None = infinite threshold: too few calibration cases for 90%
            "median_case_width_mm": med if np.isfinite(med) else None,
        }
    return out


def run(cohort: str, with_intervals: bool) -> dict:
    cases = load_cases(cohort)
    m = matched(cases)
    res = {
        "protocol": "docs/radius_width_protocol.md",
        "cohort": cohort,
        "cases": len(cases),
        "landmarks": int(sum(len(d["error"]) for d in cases)),
        "status": "exploratory, re-used data",
        "matched": {
            a: {
                "scale": m["scales"][a],
                "mean_case_coverage": m["coverage"][a],
                "median_case_width_mm": float(np.median(m["widths"][a])),
                "zero_radius_share": float(np.mean(np.concatenate([d[a] == 0 for d in cases]))),
            }
            for a in ARMS
        },
        "per_case_width_mm": {
            d["case"]: {a: float(m["widths"][a][i]) for a in ARMS} for i, d in enumerate(cases)
        },
        "deployable": deployable(cases),
    }
    if with_intervals:
        draws = bootstrap(cases)
        comp = {}
        for k, (a, b) in PAIRS.items():
            lr = log_ratio(m["widths"], a, b)
            q = draws[k]
            comp[k] = {
                "median_log_ratio": float(np.median(lr)),
                "width_ratio": float(np.exp(np.median(lr))),
                "ci95": [float(np.quantile(q, 0.025)), float(np.quantile(q, 0.975))],
                "ci975": [float(np.quantile(q, 0.0125)), float(np.quantile(q, 0.9875))],
                "cases_narrower": int(np.sum(lr < 0)),
                "width_ratio_ci95": [
                    float(np.exp(np.quantile(q, 0.025))),
                    float(np.exp(np.quantile(q, 0.975))),
                ],
            }
        for k in ("W1_spread_vs_constant", "W2_spread_vs_sigma_h"):
            hi95, hi975 = comp[k]["ci95"][1], comp[k]["ci975"][1]
            lo95, lo975 = comp[k]["ci95"][0], comp[k]["ci975"][0]
            if hi975 < 0:
                comp[k]["verdict"] = "spread_narrower"
            elif lo975 > 0:
                comp[k]["verdict"] = "spread_wider"
            elif hi95 < 0 or lo95 > 0:
                comp[k]["verdict"] = "95_only_not_claimed"
            else:
                comp[k]["verdict"] = "no_difference_shown"
        res["comparisons"] = comp
        res["bootstrap"] = {"resamples": RESAMPLES, "seed": SEED, "refit_scale": True}
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    out = {"ldq": run("ldq", True), "popi": run("popi", False)}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(out, indent=1, sort_keys=True, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
