"""Holm adjustment over the sign tests of Table 1 (post hoc, exploratory).

Added on 26 Dec 2026 after two outside AI readings of the MIUA draft pointed
out that the draft's sentence on multiplicity ("the Q1 rankings (p < 0.001)
would survive correction") did not match Table 1, which also lists Q1 rows at
p = 0.005 and 0.004. Nothing here changes a frozen verdict. The family is
defined once, here: every two-sided sign test printed in the Sign column of
Table 1. Rows with no sign test (radius transfer, closed form) are not in it.

Usage::

    python paper/miua2027/multiplicity.py            # write the summary
    python paper/miua2027/multiplicity.py --check    # fail if it is stale
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "results" / "exploratory" / "multiplicity.json"
ALPHA = 0.05

SENSITIVITY = "results/paper_sensitivity/summary.json"
# (name in Table 1, source file, dotted key of the two-sided sign-test p)
FAMILY: list[tuple[str, str, str]] = [
    ("Q1 hyperparameter ensemble, LDQ", SENSITIVITY, "sign_tests.base_rank.p"),
    ("Q1 elastix offsets, LDQ", SENSITIVITY, "sign_tests.elx_rank.p"),
    ("Q1 uniGradICON, LDQ", SENSITIVITY, "sign_tests.ugi_rank.p"),
    ("Q1 DIR-Lab expert", SENSITIVITY, "sign_tests.dl_rank.p"),
    ("Q1 abdomen", SENSITIVITY, "sign_tests.abd_rank.p"),
    ("Q1 liver", SENSITIVITY, "sign_tests.liv_rank.p"),
    (
        "Q1 held-out liver, own setting",
        "results/abdomen_good/step2.json",
        "H1_disagreement_ranks_error.sign_test_two_sided_p",
    ),
    (
        "Q1 held-out abdomen, ConvexAdam",
        "results/abdomen_good/heldout.json",
        "H1_disagreement_ranks_error.sign_test_two_sided_p",
    ),
    ("Q1 equivariance, B-spline against offsets", SENSITIVITY, "sign_tests.eq_bspline.p"),
    ("Q1 size-matched", SENSITIVITY, "sign_tests.size_matched.p"),
    (
        "Q1 BraTS-Reg equal cost",
        "results/bratsreg_equal_cost/compare.json",
        "readings.physical.ranking.H1.sign_test_two_sided_p",
    ),
    ("Q2 elastix against ICE, LDQ", SENSITIVITY, "sign_tests.elx_ice.p"),
    ("Q2 uniGradICON against ICE, LDQ", SENSITIVITY, "sign_tests.ugi_ice.p"),
    ("Q2 DIR-Lab against ICE", SENSITIVITY, "sign_tests.dl_ice.p"),
    ("Q2 single pair", SENSITIVITY, "sign_tests.pair.p"),
    ("Q2 forest, elastix", SENSITIVITY, "sign_tests.forest_elx.p"),
    ("Q2 forest, uniGradICON", SENSITIVITY, "sign_tests.forest_ugi.p"),
    ("Q2 COPDgene combined against ICE", SENSITIVITY, "sign_tests.copd_ice.p"),
    (
        "Q2 Lung250M-4B combined against disagreement",
        "results/breathhold/lung250.json",
        "combined_minus_spread.sign_test_two_sided_p",
    ),
    ("Q3 learned radius, abdomen", SENSITIVITY, "sign_tests.sharp_abd.p"),
    ("Q3 learned radius, liver", SENSITIVITY, "sign_tests.sharp_liv.p"),
]


def _get(data: dict, dotted: str) -> float:
    node = data
    for part in dotted.split("."):
        node = node[part]
    return float(node)


def holm(pvalues: list[float]) -> list[float]:
    """Holm step-down adjusted p-values, in the input order."""
    m = len(pvalues)
    order = sorted(range(m), key=lambda i: pvalues[i])
    adjusted = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * pvalues[i]))
        adjusted[i] = running
    return adjusted


def brats_ties() -> dict:
    """Wins, losses and ties of the BraTS-Reg H1 comparison, from the per-case records.

    The frozen compare.json gives wins and the sign-test p (ties dropped) but not
    the tie count, so Table 1 printed wins over all 140 cases.
    """
    wins = losses = ties = 0
    for path in sorted((ROOT / "results" / "bratsreg_equal_cost" / "records").glob("*.json")):
        record = json.loads(path.read_text())
        if record.get("status") != "complete" or "physical" not in record.get("readings", {}):
            continue
        scores = record["readings"]["physical"]["scores"]
        first, second = scores["tian9"]["rho"], scores["tm9"]["rho"]
        if first is None or second is None:
            continue
        diff = second - first
        wins += diff > 0
        losses += diff < 0
        ties += diff == 0
    return {"wins": wins, "losses": losses, "ties": ties, "untied": wins + losses}


def summary() -> dict:
    cache: dict[str, dict] = {}
    rows = []
    for name, path, key in FAMILY:
        if path not in cache:
            cache[path] = json.loads((ROOT / path).read_text())
        rows.append({"test": name, "source": f"{path}: {key}", "p": _get(cache[path], key)})
    adjusted = holm([r["p"] for r in rows])
    for r, a in zip(rows, adjusted, strict=True):
        r["holm_p"] = a
        r["below_alpha"] = a < ALPHA
    by_name = {r["test"]: r for r in rows}
    q1 = [r for r in rows if r["test"].startswith("Q1")]
    return {
        "note": (
            "Post hoc, exploratory. Holm over every sign test in Table 1 of the MIUA draft; "
            "frozen verdicts unchanged."
        ),
        "alpha": ALPHA,
        "tests": len(rows),
        "below_alpha": sum(r["below_alpha"] for r in rows),
        "q1_tests": len(q1),
        "q1_below_alpha": sum(r["below_alpha"] for r in q1),
        "dirlab_rank_holm_p": by_name["Q1 DIR-Lab expert"]["holm_p"],
        "base_rank_holm_p": by_name["Q1 hyperparameter ensemble, LDQ"]["holm_p"],
        "brats_holm_p": by_name["Q1 BraTS-Reg equal cost"]["holm_p"],
        "copd_holm_p": by_name["Q2 COPDgene combined against ICE"]["holm_p"],
        "brats_h1_counts": brats_ties(),
        "rows": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    text = json.dumps(summary(), indent=2) + "\n"
    if args.check:
        if not OUT.exists() or OUT.read_text() != text:
            print("results/exploratory/multiplicity.json is stale", file=sys.stderr)
            return 1
        print("MULTIPLICITY CURRENT")
        return 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
