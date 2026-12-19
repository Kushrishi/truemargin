"""Secondary analyses for the MIUA draft, added after an outside review.

Nothing here replaces a frozen primary rule. Two things are computed from the
records already in ``results/``:

1. A two-sided exact sign test for every per-case comparison in Table 1, read
   from the per-case values each study wrote. Ties (difference exactly zero)
   are dropped. This is a sensitivity analysis for the small-sample percentile
   bootstrap; the frozen verdicts stay as they are.
2. A fixed review budget on the single-pair cases (post hoc): in each case the
   10% of landmarks with the highest signal are "reviewed", and the share of
   landmarks with error above a threshold that fall in that 10% is recorded.

Usage::

    python paper/miua2027/sensitivity.py            # write the summary
    python paper/miua2027/sensitivity.py --check    # fail if it is stale
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
from scipy.stats import binomtest, rankdata

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from truemargin import open_lung  # noqa: E402

OUT = ROOT / "results" / "paper_sensitivity" / "summary.json"
BUDGET = 0.10
THRESHOLDS_MM = (2.0, 3.0, 5.0)
MAIN_THRESHOLD_MM = 3.0


def _load(rel: str) -> Any:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def sign(diffs: list[float]) -> dict[str, Any]:
    d = np.asarray(diffs, dtype=np.float64)
    if not np.isfinite(d).all():
        raise ValueError("non-finite paired difference")
    nonzero = d[d != 0]
    k, n = int(np.sum(nonzero > 0)), int(nonzero.size)
    return {"better": k, "cases": n, "ties": int(d.size - n), "p": binomtest(k, n).pvalue}


def counted(k: int, n: int) -> dict[str, Any]:
    """Sign test from a study's own count when per-case values were not kept."""
    return {"better": int(k), "cases": int(n), "ties": 0, "p": binomtest(k, n).pvalue}


def _rhos(block: dict[str, Any], signal: str) -> dict[str, float]:
    out = {}
    for case, rec in block["cases"].items():
        sig = rec.get("signals", {}).get(signal, {})
        if sig.get("status") == "complete" and sig.get("rho") is not None:
            out[case] = float(sig["rho"])
    return out


def positive(block: dict[str, Any]) -> dict[str, Any]:
    return sign(list(_rhos(block, "spread").values()))


def spread_minus(block: dict[str, Any], other: str) -> dict[str, Any]:
    s, o = _rhos(block, "spread"), _rhos(block, other)
    return sign([s[c] - o[c] for c in sorted(s) if c in o])


def sign_tests() -> dict[str, Any]:
    base = _load("results/open_lung/summary.json")["cohorts"]["ldq"]["primary"]
    elx = _load("results/open_lung_elastix/summary.json")["cohorts"]["ldq"]["primary"]
    ugi = _load("results/open_lung_unigradicon/summary.json")["cohorts"]["ldq"]["primary"]
    al = _load("results/abdomen_liver_elastix/summary.json")["cohorts"]
    dl = _load("results/dirlab_elastix/primary_9.json")["ranking"]["cohorts"]["dirlab"]["primary"]
    cpd = _load("results/combined_ranker/copdgene.json")
    rtp = _load("results/round_trip_pair/compare.json")
    le = _load("results/open_lung_learned/elastix.json")["cohorts"]["ldq"]["cases"]
    lu = _load("results/open_lung_learned/unigradicon.json")["cohorts"]["ldq"]["cases"]
    eq = _load("results/open_lung_equivariance/bspline/compare_offset9.json")["ldq"]
    lc = _load("results/learned_vs_constant/abdomen_liver.json")["cohorts"]
    sm = _load("results/size_matched_equivariance/compare.json")["pairs"]
    sm = sm["translation50_minus_offset50"]["primary"]["ranking_spread_rho"]

    def forest(cases: dict[str, Any]) -> dict[str, Any]:
        return sign([v["learned_rho"] - v["spread_rho"] for _, v in sorted(cases.items())])

    def sharp(block: dict[str, Any]) -> dict[str, Any]:
        b = block["primary_log_mean_radius_ratio_grouped_to_constant"]
        return counted(b["grouped_narrower_cases"], b["cases"])

    out = {
        "base_rank": positive(base),
        "elx_rank": positive(elx),
        "ugi_rank": positive(ugi),
        "dl_rank": positive(dl),
        "abd_rank": positive(al["abd"]["primary"]),
        "liv_rank": positive(al["liv"]["primary"]),
        "elx_ice": spread_minus(elx, "ice"),
        "ugi_ice": spread_minus(ugi, "ice"),
        "dl_ice": spread_minus(dl, "ice"),
        "abd_ice": spread_minus(al["abd"]["primary"], "ice"),
        "pair": sign(
            [
                v["pair_vs_own_error"]["rho"] - v["spread_vs_mean_error"]["rho"]
                for _, v in sorted(rtp["per_case"].items())
                if v["pair_vs_own_error"]["rho"] is not None
                and v["spread_vs_mean_error"]["rho"] is not None
            ]
        ),
        "copd_ice": sign(
            [v["combined_rho"] - v["ice_rho"] for _, v in sorted(cpd["per_case"].items())]
        ),
        "forest_elx": forest(le),
        "forest_ugi": forest(lu),
        "eq_bspline": counted(
            eq["ranking_spread_rho"]["bspline_better_cases"], eq["ranking_spread_rho"]["cases"]
        ),
        # Per-case values are not kept for this study; use its own sign test.
        "size_matched": {
            "better": int(sm["translation50_better_cases"]),
            "cases": int(sm["cases"]),
            "ties": None,
            "p": float(sm["sign_test_two_sided_p"]),
        },
        "sharp_abd": sharp(lc["abd:primary"]),
        "sharp_liv": sharp(lc["liv:primary"]),
    }
    # Cross-check the counts the studies themselves reported.
    assert out["pair"]["better"] == rtp["H1_pair_own_minus_spread"]["first_better_cases"]
    assert out["copd_ice"]["better"] == cpd["combined_minus_ice"]["combined_better_cases"]
    elx_cmp = elx["summary"]["comparators"]["ice"]
    assert out["elx_ice"]["better"] == elx_cmp["spread_better_cases"]
    assert out["dl_ice"]["better"] == dl["summary"]["comparators"]["ice"]["spread_better_cases"]
    return out


def _array(values: list[Any]) -> np.ndarray:
    return np.asarray([np.nan if v is None else v for v in values], dtype=np.float64)


def caught(signal: np.ndarray, error: np.ndarray, threshold: float) -> float | None:
    keep = np.isfinite(signal) & np.isfinite(error)
    signal, error = signal[keep], error[keep]
    large = error > threshold
    if not large.any():
        return None
    reviewed = np.argsort(-signal, kind="stable")[: int(np.ceil(BUDGET * signal.size))]
    return float(large[reviewed].sum() / large.sum())


def review_budget() -> dict[str, Any]:
    pairs = ROOT / "results" / "round_trip_pair" / "cases"
    ens = ROOT / "results" / "open_lung_elastix" / "cases"
    per: dict[float, dict[str, dict[str, float]]] = {t: {} for t in THRESHOLDS_MM}
    for path in sorted(pairs.glob("ldq_case*.json")):
        pair = json.loads(path.read_text(encoding="utf-8"))
        if pair.get("status") != "complete":
            continue
        e_path = ens / path.name
        if not e_path.exists():
            continue
        ensemble = json.loads(e_path.read_text(encoding="utf-8"))
        p = pair["readings"]["primary"]["values"]
        e = ensemble["readings"]["primary"]["values"]
        spread, ice, err = _array(e["spread_mm"]), _array(e["ice_mm"]), _array(e["error_mm"])
        both = np.isfinite(spread) & np.isfinite(ice)
        combined = np.full(spread.shape, np.nan)
        combined[both] = 0.4 * rankdata(spread[both]) + 0.6 * rankdata(ice[both])
        signals = {
            "spread": (spread, err),
            "ice": (ice, err),
            "combined": (combined, err),
            "pair": (_array(p["ice_mm"]), _array(p["error_mm"])),
        }
        for t in THRESHOLDS_MM:
            row = {k: caught(s, y, t) for k, (s, y) in signals.items()}
            if all(v is not None for v in row.values()):
                per[t][pair["case"]] = row
    out: dict[str, Any] = {"budget": BUDGET, "main_threshold_mm": MAIN_THRESHOLD_MM}
    for t, cases in per.items():
        block: dict[str, Any] = {"cases": len(cases)}
        for k in ("spread", "ice", "combined", "pair"):
            block[f"{k}_median"] = float(np.median([v[k] for v in cases.values()]))
        diff = np.asarray([v["pair"] - v["spread"] for v in cases.values()])
        lo, hi = open_lung.bootstrap_median_interval(diff)
        block["pair_minus_spread"] = {"median": float(np.median(diff)), "ci": [lo, hi]}
        out[f"{t:g}mm"] = block
    return out


def build() -> dict[str, Any]:
    return {
        "note": "Secondary, added after an outside review; frozen verdicts unchanged.",
        "sign_tests": sign_tests(),
        "review_budget_single_pair": review_budget(),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("SENSITIVITY STALE: run paper/miua2027/sensitivity.py", file=sys.stderr)
            return 1
        print("SENSITIVITY MATCH")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
