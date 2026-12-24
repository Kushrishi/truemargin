"""Exploratory: disagreement's within-case correlation by registration accuracy.

Post hoc, added after the internal review of 24 Dec 2026. Nothing here was planned,
and no result here is a test. It reads only per-case values already in the result
files (the case's mean landmark error and its Spearman correlation between
disagreement and error) and writes ``results/exploratory/accuracy_bands.json``.

Usage::

    python paper/miua2027/accuracy_bands.py           # rewrite the JSON
    python paper/miua2027/accuracy_bands.py --check   # exit 1 if it is stale
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

import numpy as np
from scipy.stats import spearmanr

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))

from make_figures import cohorts  # noqa: E402

OUT = ROOT / "results" / "exploratory" / "accuracy_bands.json"
BANDS = ((0.0, 2.0, "under_2mm"), (2.0, 5.0, "2_to_5mm"), (5.0, 10.0, "5_to_10mm"))
SEED = 20261219
RESAMPLES = 10_000


def _heldout(rel: str) -> list[tuple[str, float, float]]:
    data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
    return [
        (case, rec["rho_disagreement"], rec["mean_error_mm"])
        for case, rec in sorted(data["per_case"].items())
    ]


def _median_ci(values: list[float]) -> list[float]:
    rng = np.random.default_rng(SEED)
    arr = np.asarray(values)
    meds = np.median(rng.choice(arr, size=(RESAMPLES, arr.size), replace=True), axis=1)
    return [float(np.percentile(meds, 2.5)), float(np.percentile(meds, 97.5))]


def _bands(rows: list[tuple[str, float, float]]) -> dict:
    out = {}
    for lo, hi, name in BANDS + ((10.0, float("inf"), "10mm_or_more"),):
        rhos = [r for _, r, e in rows if lo <= e < hi]
        out[name] = {
            "cases": len(rhos),
            "median_rho": statistics.median(rhos) if rhos else None,
            "positive_cases": sum(r > 0 for r in rhos),
        }
    return out


SIGNALS = ("spread_mm", "ice_mm", "residual", "displacement_mm", "jacobian_deviation")
HELDOUT_CASES = {
    "Held-out liver (elastix, own setting)": "results/abdomen_good/step2/cases",
    "Held-out abdomen (ConvexAdam)": "results/abdomen_good/heldout/cases",
}


def _other_signals(rel: str) -> dict:
    """Within-case Spearman of each recorded signal against landmark error."""
    rhos: dict[str, dict[str, float]] = {s: {} for s in SIGNALS}
    for path in sorted((ROOT / rel).glob("*.json")):
        values = json.loads(path.read_text(encoding="utf-8"))["readings"]["primary"]["values"]
        for sig in SIGNALS:
            if values.get(sig) is not None:
                rhos[sig][path.stem] = float(spearmanr(values[sig], values["error_mm"])[0])
    out: dict = {}
    for sig in SIGNALS:
        out[sig] = {"cases": len(rhos[sig]), "median_rho": statistics.median(rhos[sig].values())}
    for sig in ("residual", "displacement_mm", "jacobian_deviation"):
        common = sorted(set(rhos["spread_mm"]) & set(rhos[sig]))
        diffs = [rhos["spread_mm"][c] - rhos[sig][c] for c in common]
        out[f"spread_minus_{sig}"] = {
            "cases": len(diffs),
            "median": statistics.median(diffs),
            "median_95": _median_ci(diffs),
            "spread_higher": sum(d > 0 for d in diffs),
        }
    return out


def build() -> dict:
    sets: dict[str, list[tuple[str, float, float]]] = {}
    for c in cohorts():
        sets[f"{c['label']} ({c['backbone']})"] = [(k, s, e) for k, s, _, e in c["rows"]]
    sets["Held-out liver (elastix, own setting)"] = _heldout("results/abdomen_good/step2.json")
    sets["Held-out abdomen (ConvexAdam)"] = _heldout("results/abdomen_good/heldout.json")
    pooled = [row for rows in sets.values() for row in rows]
    under2 = [(name, k, r) for name, rows in sets.items() for k, r, e in rows if e < 2.0]
    result: dict = {
        "status": "exploratory, post hoc (internal review, 24 Dec 2026); not a test",
        "by_set": {name: _bands(rows) for name, rows in sets.items()},
        "pooled_case_analyses": _bands(pooled),
        "under_2mm_not_positive": [
            {"set": name, "case": k, "rho": r} for name, k, r in under2 if r <= 0
        ],
        "heldout_without_10mm_or_more": {},
    }
    for name in ("Held-out liver (elastix, own setting)", "Held-out abdomen (ConvexAdam)"):
        kept = [r for _, r, e in sets[name] if e < 10.0]
        result["heldout_without_10mm_or_more"][name] = {
            "cases": len(kept),
            "dropped": len(sets[name]) - len(kept),
            "median_rho": statistics.median(kept),
            "median_rho_95": _median_ci(kept),
        }
    result["heldout_other_signals"] = {
        name: _other_signals(rel) for name, rel in HELDOUT_CASES.items()
    }
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = json.dumps(build(), indent=2, sort_keys=True) + "\n"
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("ACCURACY_BANDS STALE: run python paper/miua2027/accuracy_bands.py")
            return 1
        print("ACCURACY_BANDS MATCH")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
