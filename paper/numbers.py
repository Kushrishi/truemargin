"""Write paper/numbers.tex: every result number the preprint quotes.

Usage::

    python paper/numbers.py            # rewrite paper/numbers.tex
    python paper/numbers.py --check    # exit 1 if paper/numbers.tex is stale

Each macro names the result file and the field it is copied from, so a number in
the manuscript can be traced to the run that produced it. Digits are rounded
half-to-even by Python's format specifier, to the places given in SPEC.
"""

from __future__ import annotations

import argparse
import json
import sys
from functools import reduce
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "paper" / "numbers.tex"

BASE = "results/open_lung/summary.json"
ELX = "results/open_lung_elastix/summary.json"
CMP = "results/open_lung_elastix/compare.json"

LDQ = "cohorts.ldq.primary.summary"
POPI = "cohorts.popi.primary.summary"

# (macro name, file, dotted path, format). A path element that is an integer
# indexes a list. Format "int" prints an integer with a thousands separator,
# "p" prints a one-sided p value, "%" prints a fraction as a percentage with
# one decimal, otherwise it is a Python format spec.
SPEC: list[tuple[str, str, str, str]] = [
    # Baseline, Lung-DIR-QA
    ("BaseLdqCases", BASE, f"{LDQ}.assessable_cases", "int"),
    ("BaseLdqLandmarks", BASE, f"{LDQ}.landmarks", "int"),
    ("BaseLdqRho", BASE, f"{LDQ}.spread_median_rho", ".2f"),
    ("BaseLdqRhoLo", BASE, f"{LDQ}.spread_median_rho_95.0", ".2f"),
    ("BaseLdqRhoHi", BASE, f"{LDQ}.spread_median_rho_95.1", ".2f"),
    ("BaseLdqPos", BASE, f"{LDQ}.spread_positive_cases", "int"),
    ("BaseLdqP", BASE, f"{LDQ}.spread_sign_test_one_sided_p", "p"),
    ("BaseLdqIceRho", BASE, f"{LDQ}.comparators.ice.median_rho", ".2f"),
    ("BaseLdqIceDiff", BASE, f"{LDQ}.comparators.ice.spread_minus_comparator_median", ".2f"),
    ("BaseLdqIceLo", BASE, f"{LDQ}.comparators.ice.spread_minus_comparator_95.0", ".2f"),
    ("BaseLdqIceHi", BASE, f"{LDQ}.comparators.ice.spread_minus_comparator_95.1", ".2f"),
    ("BaseLdqDispRho", BASE, f"{LDQ}.comparators.displacement.median_rho", ".2f"),
    (
        "BaseLdqDispDiff",
        BASE,
        f"{LDQ}.comparators.displacement.spread_minus_comparator_median",
        ".2f",
    ),
    ("BaseLdqDispLo", BASE, f"{LDQ}.comparators.displacement.spread_minus_comparator_95.0", ".2f"),
    ("BaseLdqDispHi", BASE, f"{LDQ}.comparators.displacement.spread_minus_comparator_95.1", ".2f"),
    ("BaseLdqJacRho", BASE, f"{LDQ}.comparators.jacobian.median_rho", ".2f"),
    ("BaseLdqResRho", BASE, f"{LDQ}.comparators.residual.median_rho", ".2f"),
    ("BaseLdqCovMean", BASE, "cohorts.ldq.calibration.spread.90.mean_case_coverage", "%"),
    ("BaseLdqCovMin", BASE, "cohorts.ldq.calibration.spread.90.min_case_coverage", "%"),
    (
        "BaseLdqRadius",
        BASE,
        "cohorts.ldq.calibration.spread.90.median_of_case_median_radius_mm",
        ".1f",
    ),
    # Baseline, POPI
    ("BasePopiCases", BASE, f"{POPI}.assessable_cases", "int"),
    ("BasePopiLandmarks", BASE, f"{POPI}.landmarks", "int"),
    ("BasePopiRho", BASE, f"{POPI}.spread_median_rho", ".2f"),
    ("BasePopiRhoLo", BASE, f"{POPI}.spread_median_rho_95.0", ".2f"),
    ("BasePopiRhoHi", BASE, f"{POPI}.spread_median_rho_95.1", ".2f"),
    ("BasePopiPos", BASE, f"{POPI}.spread_positive_cases", "int"),
    ("BasePopiIceRho", BASE, f"{POPI}.comparators.ice.median_rho", ".2f"),
    ("BasePopiResRho", BASE, f"{POPI}.comparators.residual.median_rho", ".2f"),
    ("BasePopiJacRho", BASE, f"{POPI}.comparators.jacobian.median_rho", ".2f"),
    # Elastix, Lung-DIR-QA
    ("ElxLdqCases", ELX, f"{LDQ}.assessable_cases", "int"),
    ("ElxLdqLandmarks", ELX, f"{LDQ}.landmarks", "int"),
    ("ElxLdqRho", ELX, f"{LDQ}.spread_median_rho", ".2f"),
    ("ElxLdqRhoLo", ELX, f"{LDQ}.spread_median_rho_95.0", ".2f"),
    ("ElxLdqRhoHi", ELX, f"{LDQ}.spread_median_rho_95.1", ".2f"),
    ("ElxLdqPos", ELX, f"{LDQ}.spread_positive_cases", "int"),
    ("ElxLdqIceRho", ELX, f"{LDQ}.comparators.ice.median_rho", ".2f"),
    ("ElxLdqIceDiff", ELX, f"{LDQ}.comparators.ice.spread_minus_comparator_median", ".2f"),
    ("ElxLdqIceLo", ELX, f"{LDQ}.comparators.ice.spread_minus_comparator_95.0", ".2f"),
    ("ElxLdqIceHi", ELX, f"{LDQ}.comparators.ice.spread_minus_comparator_95.1", ".2f"),
    ("ElxLdqDispRho", ELX, f"{LDQ}.comparators.displacement.median_rho", ".2f"),
    ("ElxLdqJacRho", ELX, f"{LDQ}.comparators.jacobian.median_rho", ".2f"),
    ("ElxLdqResRho", ELX, f"{LDQ}.comparators.residual.median_rho", ".2f"),
    ("ElxLdqResDiff", ELX, f"{LDQ}.comparators.residual.spread_minus_comparator_median", ".2f"),
    ("ElxLdqResLo", ELX, f"{LDQ}.comparators.residual.spread_minus_comparator_95.0", ".2f"),
    ("ElxLdqResHi", ELX, f"{LDQ}.comparators.residual.spread_minus_comparator_95.1", ".2f"),
    ("ElxLdqCovMean", ELX, "cohorts.ldq.calibration.spread.90.mean_case_coverage", "%"),
    ("ElxLdqCovMin", ELX, "cohorts.ldq.calibration.spread.90.min_case_coverage", "%"),
    (
        "ElxLdqRadius",
        ELX,
        "cohorts.ldq.calibration.spread.90.median_of_case_median_radius_mm",
        ".1f",
    ),
    (
        "ElxLdqIceRadius",
        ELX,
        "cohorts.ldq.calibration.ice.90.median_of_case_median_radius_mm",
        ".1f",
    ),
    ("ElxLdqIceCovMin", ELX, "cohorts.ldq.calibration.ice.90.min_case_coverage", "%"),
    # Elastix, POPI
    ("ElxPopiCases", ELX, f"{POPI}.assessable_cases", "int"),
    ("ElxPopiRho", ELX, f"{POPI}.spread_median_rho", ".2f"),
    ("ElxPopiRhoLo", ELX, f"{POPI}.spread_median_rho_95.0", ".2f"),
    ("ElxPopiRhoHi", ELX, f"{POPI}.spread_median_rho_95.1", ".2f"),
    ("ElxPopiIceRho", ELX, f"{POPI}.comparators.ice.median_rho", ".2f"),
    ("ElxPopiResRho", ELX, f"{POPI}.comparators.residual.median_rho", ".2f"),
    ("ElxPopiJacRho", ELX, f"{POPI}.comparators.jacobian.median_rho", ".2f"),
    # Elastix against baseline (paired)
    ("CmpLdqCases", CMP, "ldq.accuracy_mean_error.cases", "int"),
    ("CmpLdqErrBase", CMP, "ldq.accuracy_mean_error.baseline_median_case_mean_error_mm", ".2f"),
    ("CmpLdqErrElx", CMP, "ldq.accuracy_mean_error.elastix_median_case_mean_error_mm", ".2f"),
    ("CmpLdqErrDiff", CMP, "ldq.accuracy_mean_error.median_difference", ".2f"),
    ("CmpLdqErrLo", CMP, "ldq.accuracy_mean_error.median_difference_95.0", ".2f"),
    ("CmpLdqErrHi", CMP, "ldq.accuracy_mean_error.median_difference_95.1", ".2f"),
    ("CmpLdqErrBetter", CMP, "ldq.accuracy_mean_error.elastix_better_cases", "int"),
    ("CmpLdqRhoDiff", CMP, "ldq.ranking_spread_rho.median_difference", ".2f"),
    ("CmpLdqRhoLo", CMP, "ldq.ranking_spread_rho.median_difference_95.0", ".2f"),
    ("CmpLdqRhoHi", CMP, "ldq.ranking_spread_rho.median_difference_95.1", ".2f"),
    ("CmpLdqRhoBetter", CMP, "ldq.ranking_spread_rho.elastix_better_cases", "int"),
    ("CmpPopiCases", CMP, "popi.accuracy_mean_error.cases", "int"),
    ("CmpPopiErrBase", CMP, "popi.accuracy_mean_error.baseline_median_case_mean_error_mm", ".2f"),
    ("CmpPopiErrElx", CMP, "popi.accuracy_mean_error.elastix_median_case_mean_error_mm", ".2f"),
    ("CmpPopiErrDiff", CMP, "popi.accuracy_mean_error.median_difference", ".2f"),
    ("CmpPopiErrLo", CMP, "popi.accuracy_mean_error.median_difference_95.0", ".2f"),
    ("CmpPopiErrHi", CMP, "popi.accuracy_mean_error.median_difference_95.1", ".2f"),
]


def lookup(data: Any, path: str) -> Any:
    def step(node: Any, key: str) -> Any:
        return node[int(key)] if isinstance(node, list) else node[key]

    return reduce(step, path.split("."), data)


def fmt(value: Any, spec: str) -> str:
    if value is None:
        raise ValueError("value is missing")
    if spec == "int":
        return f"{int(value):,}".replace(",", "{,}")
    if spec == "p":
        return r"$<0.0001$" if value < 0.0001 else f"{value:.4f}"
    if spec == "%":
        return f"{100 * value:.1f}\\%"
    text = f"{value:{spec}}"
    return text.replace("-", "$-$") if text.startswith("-") else text


def render() -> str:
    cache: dict[str, Any] = {}
    lines = [
        "% Generated by paper/numbers.py from the result files named below. Do not edit.",
    ]
    for name, file, path, spec in SPEC:
        if file not in cache:
            cache[file] = json.loads((ROOT / file).read_text(encoding="utf-8"))
        value = fmt(lookup(cache[file], path), spec)
        lines.append(f"\\newcommand{{\\{name}}}{{{value}}} % {file}: {path}")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    text = render()
    if args.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("PAPER_NUMBERS STALE: run python paper/numbers.py")
            return 1
        print("PAPER_NUMBERS MATCH")
        return 0
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} ({len(SPEC)} numbers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
