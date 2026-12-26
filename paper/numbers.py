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
UGI = "results/open_lung_unigradicon/summary.json"
UCB = "results/open_lung_unigradicon/compare_baseline.json"
UCE = "results/open_lung_unigradicon/compare_elastix.json"
LB = "results/open_lung_learned/baseline.json"
LE = "results/open_lung_learned/elastix.json"
LU = "results/open_lung_learned/unigradicon.json"
CAL = "results/open_lung_calibration/summary.json"
TRE = "results/open_lung_tre/summary.json"
ALS = "results/abdomen_liver_elastix/summary.json"
DLB = "results/dirlab_elastix/primary_9.json"
CPD = "results/combined_ranker/copdgene.json"
RGL = "results/ruggieri_head_to_head/ldq.json"
RGA = "results/ruggieri_head_to_head/abd.json"
RGV = "results/ruggieri_head_to_head/liv.json"
EQT = "results/open_lung_equivariance/translation/compare_offset9.json"
EQB = "results/open_lung_equivariance/bspline/compare_offset9.json"
ALT = "results/abdomen_liver_elastix/transfer.json"
ALTRE = "results/abdomen_liver_tre/summary.json"
ALEP = "results/error_predictor_v2/abdomen_liver.json"
ALCT = "results/closure_test/abdomen_liver.json"
ALLC = "results/learned_vs_constant/abdomen_liver.json"

LDQ = "cohorts.ldq.primary.summary"
POPI = "cohorts.popi.primary.summary"

# (macro name, file, dotted path, format). A path element that is an integer
# indexes a list. Format "int" prints an integer with a thousands separator,
# "p" prints a one-sided p value, "%" prints a fraction as a percentage with
# one decimal ("%0" with none), "len" prints the length of a list, otherwise
# it is a Python format spec.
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
    ("BasePopiDispRho", BASE, f"{POPI}.comparators.displacement.median_rho", ".2f"),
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
    ("ElxPopiDispRho", ELX, f"{POPI}.comparators.displacement.median_rho", ".2f"),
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
    # uniGradICON
    ("UgiLdqCases", UGI, f"{LDQ}.assessable_cases", "int"),
    ("UgiLdqLandmarks", UGI, f"{LDQ}.landmarks", "int"),
    ("UgiLdqRho", UGI, f"{LDQ}.spread_median_rho", ".2f"),
    ("UgiLdqRhoLo", UGI, f"{LDQ}.spread_median_rho_95.0", ".2f"),
    ("UgiLdqRhoHi", UGI, f"{LDQ}.spread_median_rho_95.1", ".2f"),
    ("UgiLdqPos", UGI, f"{LDQ}.spread_positive_cases", "int"),
    ("UgiLdqIceRho", UGI, f"{LDQ}.comparators.ice.median_rho", ".2f"),
    ("UgiLdqIceDiff", UGI, f"{LDQ}.comparators.ice.spread_minus_comparator_median", ".2f"),
    ("UgiLdqIceLo", UGI, f"{LDQ}.comparators.ice.spread_minus_comparator_95.0", ".2f"),
    ("UgiLdqIceHi", UGI, f"{LDQ}.comparators.ice.spread_minus_comparator_95.1", ".2f"),
    ("UgiLdqResRho", UGI, f"{LDQ}.comparators.residual.median_rho", ".2f"),
    ("UgiLdqJacRho", UGI, f"{LDQ}.comparators.jacobian.median_rho", ".2f"),
    ("UgiLdqDispRho", UGI, f"{LDQ}.comparators.displacement.median_rho", ".2f"),
    ("UgiLdqCovMean", UGI, "cohorts.ldq.calibration.spread.90.mean_case_coverage", "%"),
    ("UgiLdqCovMin", UGI, "cohorts.ldq.calibration.spread.90.min_case_coverage", "%"),
    (
        "UgiLdqRadius",
        UGI,
        "cohorts.ldq.calibration.spread.90.median_of_case_median_radius_mm",
        ".1f",
    ),
    (
        "UgiLdqIceRadius",
        UGI,
        "cohorts.ldq.calibration.ice.90.median_of_case_median_radius_mm",
        ".1f",
    ),
    ("UgiLdqIceCovMin", UGI, "cohorts.ldq.calibration.ice.90.min_case_coverage", "%"),
    ("UgiPopiCases", UGI, f"{POPI}.assessable_cases", "int"),
    ("UgiPopiLandmarks", UGI, f"{POPI}.landmarks", "int"),
    ("UgiPopiRho", UGI, f"{POPI}.spread_median_rho", ".2f"),
    ("UgiPopiRhoLo", UGI, f"{POPI}.spread_median_rho_95.0", ".2f"),
    ("UgiPopiRhoHi", UGI, f"{POPI}.spread_median_rho_95.1", ".2f"),
    ("UgiPopiIceRho", UGI, f"{POPI}.comparators.ice.median_rho", ".2f"),
    ("UgiPopiResRho", UGI, f"{POPI}.comparators.residual.median_rho", ".2f"),
    ("UgiPopiJacRho", UGI, f"{POPI}.comparators.jacobian.median_rho", ".2f"),
    ("UgiPopiDispRho", UGI, f"{POPI}.comparators.displacement.median_rho", ".2f"),
    ("UgiPopiIceDiff", UGI, f"{POPI}.comparators.ice.spread_minus_comparator_median", ".2f"),
    ("UgiPopiIceLo", UGI, f"{POPI}.comparators.ice.spread_minus_comparator_95.0", ".2f"),
    ("UgiPopiIceHi", UGI, f"{POPI}.comparators.ice.spread_minus_comparator_95.1", ".2f"),
    ("UgiLdqErr", UCB, "ldq.accuracy_mean_error.unigradicon_median_case_mean_error_mm", ".2f"),
    (
        "UgiPopiErrFive",
        UCB,
        "popi.accuracy_mean_error.unigradicon_median_case_mean_error_mm",
        ".2f",
    ),
    ("UceLdqCases", UCE, "ldq.accuracy_mean_error.cases", "int"),
    ("UceLdqErrElx", UCE, "ldq.accuracy_mean_error.elastix_median_case_mean_error_mm", ".2f"),
    ("UceLdqErrUgi", UCE, "ldq.accuracy_mean_error.unigradicon_median_case_mean_error_mm", ".2f"),
    ("UceLdqErrDiff", UCE, "ldq.accuracy_mean_error.median_difference", ".2f"),
    ("UceLdqErrLo", UCE, "ldq.accuracy_mean_error.median_difference_95.0", ".2f"),
    ("UceLdqErrHi", UCE, "ldq.accuracy_mean_error.median_difference_95.1", ".2f"),
    ("UcePopiErrDiff", UCE, "popi.accuracy_mean_error.median_difference", ".2f"),
    ("UcePopiErrLo", UCE, "popi.accuracy_mean_error.median_difference_95.0", ".2f"),
    ("UcePopiErrHi", UCE, "popi.accuracy_mean_error.median_difference_95.1", ".2f"),
    ("UcePopiErrElx", UCE, "popi.accuracy_mean_error.elastix_median_case_mean_error_mm", ".2f"),
    ("UcePopiErrUgi", UCE, "popi.accuracy_mean_error.unigradicon_median_case_mean_error_mm", ".2f"),
    ("LbLdqCases", LB, "cohorts.ldq.evaluation_cases", "int"),
    ("LbLdqRho", LB, "cohorts.ldq.median_learned_rho", ".2f"),
    ("LbLdqSpreadRho", LB, "cohorts.ldq.median_spread_rho", ".2f"),
    ("LbLdqIceRho", LB, "cohorts.ldq.median_ice_rho", ".2f"),
    ("LbLdqVsSpread", LB, "cohorts.ldq.learned_minus_spread_rho.median", ".2f"),
    ("LbLdqVsSpreadLo", LB, "cohorts.ldq.learned_minus_spread_rho.median_95.0", ".2f"),
    ("LbLdqVsSpreadHi", LB, "cohorts.ldq.learned_minus_spread_rho.median_95.1", ".2f"),
    ("LbLdqVsIce", LB, "cohorts.ldq.learned_minus_ice_rho.median", ".2f"),
    ("LbLdqVsIceLo", LB, "cohorts.ldq.learned_minus_ice_rho.median_95.0", ".2f"),
    ("LbLdqVsIceHi", LB, "cohorts.ldq.learned_minus_ice_rho.median_95.1", ".2f"),
    ("LbLdqMae", LB, "cohorts.ldq.median_learned_mae_mm", ".2f"),
    ("LbLdqMaeConst", LB, "cohorts.ldq.median_constant_mae_mm", ".2f"),
    ("LbPopiCases", LB, "cohorts.popi.evaluation_cases", "int"),
    ("LbPopiRho", LB, "cohorts.popi.median_learned_rho", ".2f"),
    ("LbPopiSpreadRho", LB, "cohorts.popi.median_spread_rho", ".2f"),
    ("LbPopiIceRho", LB, "cohorts.popi.median_ice_rho", ".2f"),
    ("LbPopiVsSpread", LB, "cohorts.popi.learned_minus_spread_rho.median", ".2f"),
    ("LbPopiVsSpreadLo", LB, "cohorts.popi.learned_minus_spread_rho.median_95.0", ".2f"),
    ("LbPopiVsSpreadHi", LB, "cohorts.popi.learned_minus_spread_rho.median_95.1", ".2f"),
    ("LbPopiVsIce", LB, "cohorts.popi.learned_minus_ice_rho.median", ".2f"),
    ("LbPopiVsIceLo", LB, "cohorts.popi.learned_minus_ice_rho.median_95.0", ".2f"),
    ("LbPopiVsIceHi", LB, "cohorts.popi.learned_minus_ice_rho.median_95.1", ".2f"),
    ("LbPopiMae", LB, "cohorts.popi.median_learned_mae_mm", ".2f"),
    ("LbPopiMaeConst", LB, "cohorts.popi.median_constant_mae_mm", ".2f"),
    ("LeLdqCases", LE, "cohorts.ldq.evaluation_cases", "int"),
    ("LeLdqRho", LE, "cohorts.ldq.median_learned_rho", ".2f"),
    ("LeLdqSpreadRho", LE, "cohorts.ldq.median_spread_rho", ".2f"),
    ("LeLdqIceRho", LE, "cohorts.ldq.median_ice_rho", ".2f"),
    ("LeLdqVsSpread", LE, "cohorts.ldq.learned_minus_spread_rho.median", ".2f"),
    ("LeLdqVsSpreadLo", LE, "cohorts.ldq.learned_minus_spread_rho.median_95.0", ".2f"),
    ("LeLdqVsSpreadHi", LE, "cohorts.ldq.learned_minus_spread_rho.median_95.1", ".2f"),
    ("LeLdqVsIce", LE, "cohorts.ldq.learned_minus_ice_rho.median", ".2f"),
    ("LeLdqVsIceLo", LE, "cohorts.ldq.learned_minus_ice_rho.median_95.0", ".2f"),
    ("LeLdqVsIceHi", LE, "cohorts.ldq.learned_minus_ice_rho.median_95.1", ".2f"),
    ("LeLdqMae", LE, "cohorts.ldq.median_learned_mae_mm", ".2f"),
    ("LeLdqMaeConst", LE, "cohorts.ldq.median_constant_mae_mm", ".2f"),
    ("LePopiCases", LE, "cohorts.popi.evaluation_cases", "int"),
    ("LePopiRho", LE, "cohorts.popi.median_learned_rho", ".2f"),
    ("LePopiSpreadRho", LE, "cohorts.popi.median_spread_rho", ".2f"),
    ("LePopiIceRho", LE, "cohorts.popi.median_ice_rho", ".2f"),
    ("LePopiVsSpread", LE, "cohorts.popi.learned_minus_spread_rho.median", ".2f"),
    ("LePopiVsSpreadLo", LE, "cohorts.popi.learned_minus_spread_rho.median_95.0", ".2f"),
    ("LePopiVsSpreadHi", LE, "cohorts.popi.learned_minus_spread_rho.median_95.1", ".2f"),
    ("LePopiVsIce", LE, "cohorts.popi.learned_minus_ice_rho.median", ".2f"),
    ("LePopiVsIceLo", LE, "cohorts.popi.learned_minus_ice_rho.median_95.0", ".2f"),
    ("LePopiVsIceHi", LE, "cohorts.popi.learned_minus_ice_rho.median_95.1", ".2f"),
    ("LePopiMae", LE, "cohorts.popi.median_learned_mae_mm", ".2f"),
    ("LePopiMaeConst", LE, "cohorts.popi.median_constant_mae_mm", ".2f"),
    ("LuLdqCases", LU, "cohorts.ldq.evaluation_cases", "int"),
    ("LuLdqRho", LU, "cohorts.ldq.median_learned_rho", ".2f"),
    ("LuLdqSpreadRho", LU, "cohorts.ldq.median_spread_rho", ".2f"),
    ("LuLdqIceRho", LU, "cohorts.ldq.median_ice_rho", ".2f"),
    ("LuLdqVsSpread", LU, "cohorts.ldq.learned_minus_spread_rho.median", ".2f"),
    ("LuLdqVsSpreadLo", LU, "cohorts.ldq.learned_minus_spread_rho.median_95.0", ".2f"),
    ("LuLdqVsSpreadHi", LU, "cohorts.ldq.learned_minus_spread_rho.median_95.1", ".2f"),
    ("LuLdqVsIce", LU, "cohorts.ldq.learned_minus_ice_rho.median", ".2f"),
    ("LuLdqVsIceLo", LU, "cohorts.ldq.learned_minus_ice_rho.median_95.0", ".2f"),
    ("LuLdqVsIceHi", LU, "cohorts.ldq.learned_minus_ice_rho.median_95.1", ".2f"),
    ("LuLdqMae", LU, "cohorts.ldq.median_learned_mae_mm", ".2f"),
    ("LuLdqMaeConst", LU, "cohorts.ldq.median_constant_mae_mm", ".2f"),
    ("LuPopiCases", LU, "cohorts.popi.evaluation_cases", "int"),
    ("LuPopiRho", LU, "cohorts.popi.median_learned_rho", ".2f"),
    ("LuPopiSpreadRho", LU, "cohorts.popi.median_spread_rho", ".2f"),
    ("LuPopiIceRho", LU, "cohorts.popi.median_ice_rho", ".2f"),
    ("LuPopiVsSpread", LU, "cohorts.popi.learned_minus_spread_rho.median", ".2f"),
    ("LuPopiVsSpreadLo", LU, "cohorts.popi.learned_minus_spread_rho.median_95.0", ".2f"),
    ("LuPopiVsSpreadHi", LU, "cohorts.popi.learned_minus_spread_rho.median_95.1", ".2f"),
    ("LuPopiVsIce", LU, "cohorts.popi.learned_minus_ice_rho.median", ".2f"),
    ("LuPopiVsIceLo", LU, "cohorts.popi.learned_minus_ice_rho.median_95.0", ".2f"),
    ("LuPopiVsIceHi", LU, "cohorts.popi.learned_minus_ice_rho.median_95.1", ".2f"),
    ("LuPopiMae", LU, "cohorts.popi.median_learned_mae_mm", ".2f"),
    ("LuPopiMaeConst", LU, "cohorts.popi.median_constant_mae_mm", ".2f"),
    ("CalElxLdqCases", CAL, "results.elastix_ldq.rms_at_most_10mm.cases", "int"),
    (
        "CalElxLdqSpreadLece",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.spread.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalElxLdqSpreadLl",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.spread.heldout_mean_loglik",
        ".2f",
    ),
    (
        "CalElxLdqSpreadBetter",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.spread.cases_loglik_better_than_constant",
        "int",
    ),
    (
        "CalElxLdqSpreadRho",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.spread.median_case_spearman",
        ".2f",
    ),
    (
        "CalElxLdqSpreadPooled",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.spread.pooled_spearman",
        ".2f",
    ),
    (
        "CalElxLdqConstLece",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.constant.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalElxLdqConstLl",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.constant.heldout_mean_loglik",
        ".2f",
    ),
    (
        "CalElxLdqRtLece",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.round_trip.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalElxLdqRtLl",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.round_trip.heldout_mean_loglik",
        ".2f",
    ),
    (
        "CalElxLdqRtBetter",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.round_trip.cases_loglik_better_than_constant",
        "int",
    ),
    (
        "CalElxLdqRtRho",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.round_trip.median_case_spearman",
        ".2f",
    ),
    (
        "CalElxLdqRtPooled",
        CAL,
        "results.elastix_ldq.rms_at_most_10mm.signals.round_trip.pooled_spearman",
        ".2f",
    ),
    ("CalElxPopiCases", CAL, "results.elastix_popi.rms_at_most_10mm.cases", "int"),
    (
        "CalElxPopiSpreadLece",
        CAL,
        "results.elastix_popi.rms_at_most_10mm.signals.spread.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalElxPopiSpreadLl",
        CAL,
        "results.elastix_popi.rms_at_most_10mm.signals.spread.heldout_mean_loglik",
        ".2f",
    ),
    (
        "CalElxPopiSpreadBetter",
        CAL,
        "results.elastix_popi.rms_at_most_10mm.signals.spread.cases_loglik_better_than_constant",
        "int",
    ),
    (
        "CalElxPopiSpreadRho",
        CAL,
        "results.elastix_popi.rms_at_most_10mm.signals.spread.median_case_spearman",
        ".2f",
    ),
    (
        "CalElxPopiSpreadPooled",
        CAL,
        "results.elastix_popi.rms_at_most_10mm.signals.spread.pooled_spearman",
        ".2f",
    ),
    (
        "CalElxPopiConstLece",
        CAL,
        "results.elastix_popi.rms_at_most_10mm.signals.constant.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalElxPopiConstLl",
        CAL,
        "results.elastix_popi.rms_at_most_10mm.signals.constant.heldout_mean_loglik",
        ".2f",
    ),
    ("CalUgiLdqCases", CAL, "results.unigradicon_ldq.rms_at_most_10mm.cases", "int"),
    (
        "CalUgiLdqSpreadLece",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.spread.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalUgiLdqSpreadLl",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.spread.heldout_mean_loglik",
        ".2f",
    ),
    (
        "CalUgiLdqSpreadBetter",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.spread.cases_loglik_better_than_constant",
        "int",
    ),
    (
        "CalUgiLdqSpreadRho",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.spread.median_case_spearman",
        ".2f",
    ),
    (
        "CalUgiLdqSpreadPooled",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.spread.pooled_spearman",
        ".2f",
    ),
    (
        "CalUgiLdqConstLece",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.constant.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalUgiLdqConstLl",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.constant.heldout_mean_loglik",
        ".2f",
    ),
    (
        "CalUgiLdqRtLece",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.round_trip.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalUgiLdqRtLl",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.round_trip.heldout_mean_loglik",
        ".2f",
    ),
    (
        "CalUgiLdqRtBetter",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.round_trip.cases_loglik_better_than_constant",
        "int",
    ),
    (
        "CalUgiLdqRtRho",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.round_trip.median_case_spearman",
        ".2f",
    ),
    (
        "CalUgiLdqRtPooled",
        CAL,
        "results.unigradicon_ldq.rms_at_most_10mm.signals.round_trip.pooled_spearman",
        ".2f",
    ),
    ("CalUgiPopiCases", CAL, "results.unigradicon_popi.rms_at_most_10mm.cases", "int"),
    (
        "CalUgiPopiSpreadLece",
        CAL,
        "results.unigradicon_popi.rms_at_most_10mm.signals.spread.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalUgiPopiSpreadLl",
        CAL,
        "results.unigradicon_popi.rms_at_most_10mm.signals.spread.heldout_mean_loglik",
        ".2f",
    ),
    (
        "CalUgiPopiSpreadBetter",
        CAL,
        "results.unigradicon_popi.rms_at_most_10mm.signals.spread.cases_loglik_better_than_constant",
        "int",
    ),
    (
        "CalUgiPopiSpreadRho",
        CAL,
        "results.unigradicon_popi.rms_at_most_10mm.signals.spread.median_case_spearman",
        ".2f",
    ),
    (
        "CalUgiPopiSpreadPooled",
        CAL,
        "results.unigradicon_popi.rms_at_most_10mm.signals.spread.pooled_spearman",
        ".2f",
    ),
    (
        "CalUgiPopiConstLece",
        CAL,
        "results.unigradicon_popi.rms_at_most_10mm.signals.constant.heldout_lece_mm",
        ".2f",
    ),
    (
        "CalUgiPopiConstLl",
        CAL,
        "results.unigradicon_popi.rms_at_most_10mm.signals.constant.heldout_mean_loglik",
        ".2f",
    ),
    ("CalRefRhoLo", CAL, "comparator.reported_landmark_spearman_range.0", ".2f"),
    ("CalRefRhoHi", CAL, "comparator.reported_landmark_spearman_range.1", ".2f"),
    ("CalRefLeceLo", CAL, "comparator.reported_lece_reference_range_mm.0", ".2f"),
    ("CalRefLeceHi", CAL, "comparator.reported_lece_reference_range_mm.1", ".2f"),
    ("CalElxAllCases", CAL, "results.elastix_ldq.all_cases.cases", "int"),
    (
        "CalElxAllSpreadBetter",
        CAL,
        "results.elastix_ldq.all_cases.signals.spread.cases_loglik_better_than_constant",
        "int",
    ),
    (
        "CalElxAllConstLece",
        CAL,
        "results.elastix_ldq.all_cases.signals.constant.heldout_lece_mm",
        ".2f",
    ),
    ("CalUgiAllCases", CAL, "results.unigradicon_ldq.all_cases.cases", "int"),
    (
        "CalUgiAllSpreadBetter",
        CAL,
        "results.unigradicon_ldq.all_cases.signals.spread.cases_loglik_better_than_constant",
        "int",
    ),
    (
        "CalUgiAllConstLece",
        CAL,
        "results.unigradicon_ldq.all_cases.signals.constant.heldout_lece_mm",
        ".2f",
    ),
    # Learn2Reg-style TRE (results/open_lung_tre, scripts/open_lung_tre_summary.py)
    ("TreBaseLdqCases", TRE, "cohorts.ldq.backbones.baseline.cases", "int"),
    ("TreBaseLdqMean", TRE, "cohorts.ldq.backbones.baseline.tre.mean", ".2f"),
    ("TreBaseLdqSd", TRE, "cohorts.ldq.backbones.baseline.tre.std", ".2f"),
    ("TreBaseLdqThirty", TRE, "cohorts.ldq.backbones.baseline.tre.tre30", ".2f"),
    ("TreBaseLdqInit", TRE, "cohorts.ldq.backbones.baseline.initial_tre.mean", ".2f"),
    ("TreBasePopiCases", TRE, "cohorts.popi.backbones.baseline.cases", "int"),
    ("TreBasePopiMean", TRE, "cohorts.popi.backbones.baseline.tre.mean", ".2f"),
    ("TreBasePopiSd", TRE, "cohorts.popi.backbones.baseline.tre.std", ".2f"),
    ("TreBasePopiThirty", TRE, "cohorts.popi.backbones.baseline.tre.tre30", ".2f"),
    ("TreBasePopiInit", TRE, "cohorts.popi.backbones.baseline.initial_tre.mean", ".2f"),
    ("TreElxLdqCases", TRE, "cohorts.ldq.backbones.elastix.cases", "int"),
    ("TreElxLdqMean", TRE, "cohorts.ldq.backbones.elastix.tre.mean", ".2f"),
    ("TreElxLdqSd", TRE, "cohorts.ldq.backbones.elastix.tre.std", ".2f"),
    ("TreElxLdqThirty", TRE, "cohorts.ldq.backbones.elastix.tre.tre30", ".2f"),
    ("TreElxLdqInit", TRE, "cohorts.ldq.backbones.elastix.initial_tre.mean", ".2f"),
    ("TreElxPopiCases", TRE, "cohorts.popi.backbones.elastix.cases", "int"),
    ("TreElxPopiMean", TRE, "cohorts.popi.backbones.elastix.tre.mean", ".2f"),
    ("TreElxPopiSd", TRE, "cohorts.popi.backbones.elastix.tre.std", ".2f"),
    ("TreElxPopiThirty", TRE, "cohorts.popi.backbones.elastix.tre.tre30", ".2f"),
    ("TreElxPopiInit", TRE, "cohorts.popi.backbones.elastix.initial_tre.mean", ".2f"),
    ("TreUgiLdqCases", TRE, "cohorts.ldq.backbones.unigradicon.cases", "int"),
    ("TreUgiLdqMean", TRE, "cohorts.ldq.backbones.unigradicon.tre.mean", ".2f"),
    ("TreUgiLdqSd", TRE, "cohorts.ldq.backbones.unigradicon.tre.std", ".2f"),
    ("TreUgiLdqThirty", TRE, "cohorts.ldq.backbones.unigradicon.tre.tre30", ".2f"),
    ("TreUgiLdqInit", TRE, "cohorts.ldq.backbones.unigradicon.initial_tre.mean", ".2f"),
    ("TreUgiPopiCases", TRE, "cohorts.popi.backbones.unigradicon.cases", "int"),
    ("TreUgiPopiMean", TRE, "cohorts.popi.backbones.unigradicon.tre.mean", ".2f"),
    ("TreUgiPopiSd", TRE, "cohorts.popi.backbones.unigradicon.tre.std", ".2f"),
    ("TreUgiPopiThirty", TRE, "cohorts.popi.backbones.unigradicon.tre.tre30", ".2f"),
    ("TreUgiPopiInit", TRE, "cohorts.popi.backbones.unigradicon.initial_tre.mean", ".2f"),
    ("TreCommonBaseMean", TRE, "cohorts.ldq.common_cases.tre.baseline.mean", ".2f"),
    ("TreCommonBaseThirty", TRE, "cohorts.ldq.common_cases.tre.baseline.tre30", ".2f"),
    ("TreCommonElxMean", TRE, "cohorts.ldq.common_cases.tre.elastix.mean", ".2f"),
    ("TreCommonElxThirty", TRE, "cohorts.ldq.common_cases.tre.elastix.tre30", ".2f"),
    ("TreCommonUgiMean", TRE, "cohorts.ldq.common_cases.tre.unigradicon.mean", ".2f"),
    ("TreCommonUgiThirty", TRE, "cohorts.ldq.common_cases.tre.unigradicon.tre30", ".2f"),
    ("TreCommonCases", TRE, "cohorts.ldq.common_cases.cases", "int"),
    # Normalized AURC (0 = oracle ranking, 1 = random), frozen protocol "Ranking curves"
    ("BaseLdqNaurc", BASE, f"{LDQ}.spread_median_normalized_aurc", ".2f"),
    ("BaseLdqIceNaurc", BASE, f"{LDQ}.comparators.ice.median_normalized_aurc", ".2f"),
    ("BaseLdqResNaurc", BASE, f"{LDQ}.comparators.residual.median_normalized_aurc", ".2f"),
    ("BaseLdqJacNaurc", BASE, f"{LDQ}.comparators.jacobian.median_normalized_aurc", ".2f"),
    ("BasePopiNaurc", BASE, f"{POPI}.spread_median_normalized_aurc", ".2f"),
    ("BasePopiIceNaurc", BASE, f"{POPI}.comparators.ice.median_normalized_aurc", ".2f"),
    ("BasePopiResNaurc", BASE, f"{POPI}.comparators.residual.median_normalized_aurc", ".2f"),
    ("BasePopiJacNaurc", BASE, f"{POPI}.comparators.jacobian.median_normalized_aurc", ".2f"),
    ("ElxLdqNaurc", ELX, f"{LDQ}.spread_median_normalized_aurc", ".2f"),
    ("ElxLdqIceNaurc", ELX, f"{LDQ}.comparators.ice.median_normalized_aurc", ".2f"),
    ("ElxLdqResNaurc", ELX, f"{LDQ}.comparators.residual.median_normalized_aurc", ".2f"),
    ("ElxLdqJacNaurc", ELX, f"{LDQ}.comparators.jacobian.median_normalized_aurc", ".2f"),
    ("ElxPopiNaurc", ELX, f"{POPI}.spread_median_normalized_aurc", ".2f"),
    ("ElxPopiIceNaurc", ELX, f"{POPI}.comparators.ice.median_normalized_aurc", ".2f"),
    ("ElxPopiResNaurc", ELX, f"{POPI}.comparators.residual.median_normalized_aurc", ".2f"),
    ("ElxPopiJacNaurc", ELX, f"{POPI}.comparators.jacobian.median_normalized_aurc", ".2f"),
    ("UgiLdqNaurc", UGI, f"{LDQ}.spread_median_normalized_aurc", ".2f"),
    ("UgiLdqIceNaurc", UGI, f"{LDQ}.comparators.ice.median_normalized_aurc", ".2f"),
    ("UgiLdqResNaurc", UGI, f"{LDQ}.comparators.residual.median_normalized_aurc", ".2f"),
    ("UgiLdqJacNaurc", UGI, f"{LDQ}.comparators.jacobian.median_normalized_aurc", ".2f"),
    ("UgiPopiNaurc", UGI, f"{POPI}.spread_median_normalized_aurc", ".2f"),
    ("UgiPopiIceNaurc", UGI, f"{POPI}.comparators.ice.median_normalized_aurc", ".2f"),
    ("UgiPopiResNaurc", UGI, f"{POPI}.comparators.residual.median_normalized_aurc", ".2f"),
    ("UgiPopiJacNaurc", UGI, f"{POPI}.comparators.jacobian.median_normalized_aurc", ".2f"),
]


def _abdomen_liver() -> list[tuple[str, str, str, str]]:
    """Macros for the elastix abdomen and liver study (primary reading)."""
    rows: list[tuple[str, str, str, str]] = []
    for name, cohort in (("Abd", "abd"), ("Liv", "liv")):
        s = f"cohorts.{cohort}.primary.summary"
        t = f"transfer.{cohort}_primary"
        k = f"cohorts.{cohort}:primary"
        rows += [
            (f"{name}Cases", ALS, f"{s}.assessable_cases", "int"),
            (f"{name}Expected", ALS, f"{s}.expected_cases", "int"),
            (f"{name}Landmarks", ALS, f"{s}.landmarks", "int"),
            (f"{name}Rho", ALS, f"{s}.spread_median_rho", ".2f"),
            (f"{name}RhoLo", ALS, f"{s}.spread_median_rho_95.0", ".2f"),
            (f"{name}RhoHi", ALS, f"{s}.spread_median_rho_95.1", ".2f"),
            (f"{name}Pos", ALS, f"{s}.spread_positive_cases", "int"),
            (f"{name}IceRho", ALS, f"{s}.comparators.ice.median_rho", ".2f"),
            (f"{name}ResRho", ALS, f"{s}.comparators.residual.median_rho", ".2f"),
            (f"{name}JacRho", ALS, f"{s}.comparators.jacobian.median_rho", ".2f"),
            (f"{name}DispRho", ALS, f"{s}.comparators.displacement.median_rho", ".2f"),
            (f"{name}Naurc", ALS, f"{s}.spread_median_normalized_aurc", ".2f"),
            (f"{name}IceNaurc", ALS, f"{s}.comparators.ice.median_normalized_aurc", ".2f"),
            (f"{name}IceDiff", ALS, f"{s}.comparators.ice.spread_minus_comparator_median", ".2f"),
            (f"{name}IceLo", ALS, f"{s}.comparators.ice.spread_minus_comparator_95.0", ".2f"),
            (f"{name}IceHi", ALS, f"{s}.comparators.ice.spread_minus_comparator_95.1", ".2f"),
            (f"{name}CovMean", ALT, f"{t}.spread.90.mean_case_coverage", "%"),
            (f"{name}CovLo", ALT, f"{t}.spread.90.mean_case_coverage_ci95.0", "%"),
            (f"{name}CovHi", ALT, f"{t}.spread.90.mean_case_coverage_ci95.1", "%"),
            (f"{name}CovMin", ALT, f"{t}.spread.90.min_case_coverage", "%"),
            (f"{name}Radius", ALT, f"{t}.spread.90.median_case_radius_mm", ".1f"),
            (f"{name}ConstCovMean", ALT, f"{t}.constant.90.mean_case_coverage", "%"),
            (f"{name}TreCases", ALTRE, f"cohorts.{cohort}.cases", "int"),
            (f"{name}TreInit", ALTRE, f"cohorts.{cohort}.initial_tre.mean", ".2f"),
            (f"{name}TreMean", ALTRE, f"cohorts.{cohort}.tre.mean", ".2f"),
            (f"{name}TreSd", ALTRE, f"cohorts.{cohort}.tre.std", ".2f"),
            (f"{name}TreThirty", ALTRE, f"cohorts.{cohort}.tre.tre30", ".2f"),
            (f"{name}ForestDiff", ALEP, f"{k}.v2_minus_spread_rho.median", ".2f"),
            (f"{name}ForestLo", ALEP, f"{k}.v2_minus_spread_rho.median_95.0", ".2f"),
            (f"{name}ForestHi", ALEP, f"{k}.v2_minus_spread_rho.median_95.1", ".2f"),
            (
                f"{name}SharpRatio",
                ALLC,
                f"{k}.primary_log_mean_radius_ratio_grouped_to_constant.median_ratio",
                ".2f",
            ),
            (f"{name}FlagRatio", ALCT, f"{k}.landmark_flagged_vs_unflagged.median_ratio", ".2f"),
        ]
    for name, reading in (("LivOne", "sensitivity_one_based"), ("LivZ", "sensitivity_z_one_based")):
        s = f"cohorts.liv.{reading}.summary"
        rows += [
            (f"{name}Rho", ALS, f"{s}.spread_median_rho", ".2f"),
            (f"{name}RhoLo", ALS, f"{s}.spread_median_rho_95.0", ".2f"),
            (f"{name}RhoHi", ALS, f"{s}.spread_median_rho_95.1", ".2f"),
        ]
    return rows


SPEC += _abdomen_liver()

_DL = "ranking.cohorts.dirlab.primary.summary"
_DT = "radius_transfer.spread.90"
SPEC += [
    ("DlCases", DLB, f"{_DL}.assessable_cases", "int"),
    ("DlLandmarks", DLB, f"{_DL}.landmarks", "int"),
    ("DlRho", DLB, f"{_DL}.spread_median_rho", ".2f"),
    ("DlRhoLo", DLB, f"{_DL}.spread_median_rho_95.0", ".2f"),
    ("DlRhoHi", DLB, f"{_DL}.spread_median_rho_95.1", ".2f"),
    ("DlResRho", DLB, f"{_DL}.comparators.residual.median_rho", ".2f"),
    ("DlJacRho", DLB, f"{_DL}.comparators.jacobian.median_rho", ".2f"),
    ("DlDispRho", DLB, f"{_DL}.comparators.displacement.median_rho", ".2f"),
    ("DlNaurc", DLB, f"{_DL}.spread_median_normalized_aurc", ".2f"),
    ("DlIceNaurc", DLB, f"{_DL}.comparators.ice.median_normalized_aurc", ".2f"),
    ("DlPos", DLB, f"{_DL}.spread_positive_cases", "int"),
    ("DlIceRho", DLB, f"{_DL}.comparators.ice.median_rho", ".2f"),
    ("DlIceDiff", DLB, f"{_DL}.comparators.ice.spread_minus_comparator_median", ".3f"),
    ("DlIceLo", DLB, f"{_DL}.comparators.ice.spread_minus_comparator_95.0", ".3f"),
    ("DlIceHi", DLB, f"{_DL}.comparators.ice.spread_minus_comparator_95.1", ".2f"),
    ("DlBlind", DLB, f"{_DL}.spread_blind_spots", "int"),
    ("DlCovMean", DLB, f"{_DT}.mean_case_coverage", "%"),
    ("DlCovLo", DLB, f"{_DT}.mean_case_coverage_ci95.0", "%"),
    ("DlCovHi", DLB, f"{_DT}.mean_case_coverage_ci95.1", "%"),
    ("DlCovMin", DLB, f"{_DT}.min_case_coverage", "%"),
    ("DlTre", DLB, "tre.tre.mean", ".2f"),
    ("DlTreInit", DLB, "tre.initial_tre.mean", ".2f"),
]

SPEC += [
    ("CpdCases", CPD, "cases", "int"),
    ("CpdCombRho", CPD, "median_rho.combined", ".2f"),
    ("CpdIceRho", CPD, "median_rho.ice", ".2f"),
    ("CpdSpreadRho", CPD, "median_rho.spread", ".2f"),
    ("CpdIceDiff", CPD, "combined_minus_ice.median_difference", ".3f"),
    ("CpdIceLo", CPD, "combined_minus_ice.median_difference_95.0", ".3f"),
    ("CpdIceHi", CPD, "combined_minus_ice.median_difference_95.1", ".2f"),
    ("CpdIceBetter", CPD, "combined_minus_ice.combined_better_cases", "int"),
    ("CpdIceSignP", CPD, "combined_minus_ice.sign_test_two_sided_p", ".2f"),
    ("CpdSpreadDiff", CPD, "combined_minus_spread.median_difference", ".3f"),
    ("CpdSpreadLo", CPD, "combined_minus_spread.median_difference_95.0", ".2f"),
    ("CpdSpreadHi", CPD, "combined_minus_spread.median_difference_95.1", ".2f"),
    ("CpdTre", CPD, "context_tre.tre.mean", ".1f"),
    ("CpdTreInit", CPD, "context_tre.initial_tre.mean", ".1f"),
]

_RG = "readings.primary.convergence_regime"
SPEC += [
    ("RgLdqCases", RGL, f"{_RG}.cases", "int"),
    ("RgLdqSigLece", RGL, f"{_RG}.arms.sigma_h.lece_pooled_out_of_fold_mm", ".2f"),
    ("RgLdqSpreadLece", RGL, f"{_RG}.arms.spread.lece_pooled_out_of_fold_mm", ".2f"),
    ("RgLdqConstLece", RGL, f"{_RG}.arms.constant.lece_pooled_out_of_fold_mm", ".2f"),
    ("RgLdqDiff", RGL, f"{_RG}.difference_vs_sigma_h.spread.point_mm", ".2f"),
    ("RgLdqLo", RGL, f"{_RG}.difference_vs_sigma_h.spread.ci.0", ".2f"),
    ("RgLdqHi", RGL, f"{_RG}.difference_vs_sigma_h.spread.ci.1", ".2f"),
    ("RgLdqSigRho", RGL, f"{_RG}.arms.sigma_h.median_within_case_rho", ".2f"),
    ("RgLdqSpreadRho", RGL, f"{_RG}.arms.spread.median_within_case_rho", ".2f"),
    ("RgAbdDiff", RGA, f"{_RG}.difference_vs_sigma_h.spread.point_mm", ".2f"),
    ("RgAbdLo", RGA, f"{_RG}.difference_vs_sigma_h.spread.ci.0", ".2f"),
    ("RgAbdHi", RGA, f"{_RG}.difference_vs_sigma_h.spread.ci.1", ".2f"),
    ("RgLivDiff", RGV, f"{_RG}.difference_vs_sigma_h.spread.point_mm", ".2f"),
    ("RgLivLo", RGV, f"{_RG}.difference_vs_sigma_h.spread.ci.0", ".2f"),
    ("RgLivHi", RGV, f"{_RG}.difference_vs_sigma_h.spread.ci.1", ".2f"),
]

SPEC += [
    ("EqTransDiff", EQT, "ldq.ranking_spread_rho.median_difference", ".3f"),
    ("EqTransLo", EQT, "ldq.ranking_spread_rho.median_difference_95.0", ".3f"),
    ("EqTransHi", EQT, "ldq.ranking_spread_rho.median_difference_95.1", ".3f"),
    ("EqTransBetter", EQT, "ldq.ranking_spread_rho.translation_better_cases", "int"),
    ("EqCases", EQT, "ldq.ranking_spread_rho.cases", "int"),
    ("EqBsplDiff", EQB, "ldq.ranking_spread_rho.median_difference", ".2f"),
    ("EqBsplLo", EQB, "ldq.ranking_spread_rho.median_difference_95.0", ".2f"),
    ("EqBsplHi", EQB, "ldq.ranking_spread_rho.median_difference_95.1", ".2f"),
    ("EqBsplErr", EQB, "ldq.accuracy_mean_error.bspline_median_case_mean_error_mm", ".2f"),
    ("EqOffErr", EQB, "ldq.accuracy_mean_error.offset9_median_case_mean_error_mm", ".2f"),
]

RTP = "results/round_trip_pair/compare.json"
_H1 = "H1_pair_own_minus_spread"
_H3 = "H3_pair_mean_minus_ice_mean"
SPEC += [
    ("RtpCases", RTP, "assessable_cases", "int"),
    ("RtpPairRho", RTP, "median_rho.pair_vs_own_error", ".2f"),
    ("RtpSpreadRho", RTP, "median_rho.spread_vs_mean_error", ".2f"),
    ("RtpPrimDiff", RTP, f"{_H1}.median_difference", ".3f"),
    ("RtpPrimLo", RTP, f"{_H1}.median_difference_95.0", ".3f"),
    ("RtpPrimHi", RTP, f"{_H1}.median_difference_95.1", ".3f"),
    ("RtpPrimBetter", RTP, f"{_H1}.first_better_cases", "int"),
    ("RtpAvgDiff", RTP, f"{_H3}.median_difference", ".3f"),
    ("RtpAvgLo", RTP, f"{_H3}.median_difference_95.0", ".3f"),
    ("RtpAvgHi", RTP, f"{_H3}.median_difference_95.1", ".3f"),
    ("RtpErrPair", RTP, "context.median_case_mean_error_pair_mm", ".2f"),
    ("RtpErrEns", RTP, "context.median_case_mean_error_ensemble_mm", ".2f"),
    ("RtpBlindPair", RTP, "context.blind_spots_pair", "int"),
    ("RtpBlindSpread", RTP, "context.blind_spots_spread", "int"),
]

SEN = "results/paper_sensitivity/summary.json"
_SG = "sign_tests"
_RB = "review_budget_single_pair.3mm"
SPEC += [
    ("SgBaseRankK", SEN, f"{_SG}.base_rank.better", "int"),
    ("SgBaseRankN", SEN, f"{_SG}.base_rank.cases", "int"),
    ("SgBaseRankP", SEN, f"{_SG}.base_rank.p", "pv"),
    ("SgElxRankK", SEN, f"{_SG}.elx_rank.better", "int"),
    ("SgElxRankN", SEN, f"{_SG}.elx_rank.cases", "int"),
    ("SgElxRankP", SEN, f"{_SG}.elx_rank.p", "pv"),
    ("SgUgiRankK", SEN, f"{_SG}.ugi_rank.better", "int"),
    ("SgUgiRankN", SEN, f"{_SG}.ugi_rank.cases", "int"),
    ("SgUgiRankP", SEN, f"{_SG}.ugi_rank.p", "pv"),
    ("SgDlRankK", SEN, f"{_SG}.dl_rank.better", "int"),
    ("SgDlRankN", SEN, f"{_SG}.dl_rank.cases", "int"),
    ("SgDlRankP", SEN, f"{_SG}.dl_rank.p", "pv"),
    ("SgAbdRankK", SEN, f"{_SG}.abd_rank.better", "int"),
    ("SgAbdRankN", SEN, f"{_SG}.abd_rank.cases", "int"),
    ("SgAbdRankP", SEN, f"{_SG}.abd_rank.p", "pv"),
    ("SgLivRankK", SEN, f"{_SG}.liv_rank.better", "int"),
    ("SgLivRankN", SEN, f"{_SG}.liv_rank.cases", "int"),
    ("SgLivRankP", SEN, f"{_SG}.liv_rank.p", "pv"),
    ("SgElxIceK", SEN, f"{_SG}.elx_ice.better", "int"),
    ("SgElxIceN", SEN, f"{_SG}.elx_ice.cases", "int"),
    ("SgElxIceP", SEN, f"{_SG}.elx_ice.p", "pv"),
    ("SgUgiIceK", SEN, f"{_SG}.ugi_ice.better", "int"),
    ("SgUgiIceN", SEN, f"{_SG}.ugi_ice.cases", "int"),
    ("SgUgiIceP", SEN, f"{_SG}.ugi_ice.p", "pv"),
    ("SgDlIceK", SEN, f"{_SG}.dl_ice.better", "int"),
    ("SgDlIceN", SEN, f"{_SG}.dl_ice.cases", "int"),
    ("SgDlIceP", SEN, f"{_SG}.dl_ice.p", "pv"),
    ("SgAbdIceK", SEN, f"{_SG}.abd_ice.better", "int"),
    ("SgAbdIceN", SEN, f"{_SG}.abd_ice.cases", "int"),
    ("SgAbdIceP", SEN, f"{_SG}.abd_ice.p", "pv"),
    ("SgPairK", SEN, f"{_SG}.pair.better", "int"),
    ("SgPairN", SEN, f"{_SG}.pair.cases", "int"),
    ("SgPairP", SEN, f"{_SG}.pair.p", "pv"),
    ("SgCopdIceK", SEN, f"{_SG}.copd_ice.better", "int"),
    ("SgCopdIceN", SEN, f"{_SG}.copd_ice.cases", "int"),
    ("SgCopdIceP", SEN, f"{_SG}.copd_ice.p", "pv"),
    ("SgForestElxK", SEN, f"{_SG}.forest_elx.better", "int"),
    ("SgForestElxN", SEN, f"{_SG}.forest_elx.cases", "int"),
    ("SgForestElxP", SEN, f"{_SG}.forest_elx.p", "pv"),
    ("SgForestUgiK", SEN, f"{_SG}.forest_ugi.better", "int"),
    ("SgForestUgiN", SEN, f"{_SG}.forest_ugi.cases", "int"),
    ("SgForestUgiP", SEN, f"{_SG}.forest_ugi.p", "pv"),
    ("SgEqBsplK", SEN, f"{_SG}.eq_bspline.better", "int"),
    ("SgEqBsplN", SEN, f"{_SG}.eq_bspline.cases", "int"),
    ("SgEqBsplP", SEN, f"{_SG}.eq_bspline.p", "pv"),
    ("SgSmK", SEN, f"{_SG}.size_matched.better", "int"),
    ("SgSmN", SEN, f"{_SG}.size_matched.cases", "int"),
    ("SgSmP", SEN, f"{_SG}.size_matched.p", "pv"),
    ("SgSharpAbdK", SEN, f"{_SG}.sharp_abd.better", "int"),
    ("SgSharpAbdN", SEN, f"{_SG}.sharp_abd.cases", "int"),
    ("SgSharpAbdP", SEN, f"{_SG}.sharp_abd.p", "pv"),
    ("SgSharpLivK", SEN, f"{_SG}.sharp_liv.better", "int"),
    ("SgSharpLivN", SEN, f"{_SG}.sharp_liv.cases", "int"),
    ("SgSharpLivP", SEN, f"{_SG}.sharp_liv.p", "pv"),
    ("RbCases", SEN, f"{_RB}.cases", "int"),
    ("RbSpread", SEN, f"{_RB}.spread_median", "%"),
    ("RbIce", SEN, f"{_RB}.ice_median", "%"),
    ("RbComb", SEN, f"{_RB}.combined_median", "%"),
    ("RbPair", SEN, f"{_RB}.pair_median", "%"),
    ("RbDiff", SEN, f"{_RB}.pair_minus_spread.median", "pp"),
    ("RbLo", SEN, f"{_RB}.pair_minus_spread.ci.0", "pp"),
    ("RbHi", SEN, f"{_RB}.pair_minus_spread.ci.1", "pp"),
    ("RbTwoDiff", SEN, "review_budget_single_pair.2mm.pair_minus_spread.median", "pp"),
    ("RbFiveDiff", SEN, "review_budget_single_pair.5mm.pair_minus_spread.median", "pp"),
]

SMC = "results/size_matched_equivariance/compare.json"
_SMP = "pairs.translation50_minus_offset50.primary.ranking_spread_rho"
_SMS = "pairs.translation50_minus_offset9.primary.ranking_spread_rho"
SPEC += [
    ("SmCases", SMC, f"{_SMP}.cases", "int"),
    ("SmDiff", SMC, f"{_SMP}.median_difference", ".3f"),
    ("SmLo", SMC, f"{_SMP}.median_difference_95.0", ".3f"),
    ("SmHi", SMC, f"{_SMP}.median_difference_95.1", ".3f"),
    ("SmBetter", SMC, f"{_SMP}.translation50_better_cases", "int"),
    ("SmShipDiff", SMC, f"{_SMS}.median_difference", ".3f"),
    ("SmShipLo", SMC, f"{_SMS}.median_difference_95.0", ".3f"),
    ("SmShipHi", SMC, f"{_SMS}.median_difference_95.1", ".3f"),
]

RWC = "results/radius_width/lung.json"
_RWM = "ldq.matched"
_RW2 = "ldq.comparisons.W2_spread_vs_sigma_h"
SPEC += [
    ("RwCases", RWC, "ldq.cases", "int"),
    ("RwSpread", RWC, f"{_RWM}.spread.median_case_width_mm", ".1f"),
    ("RwSig", RWC, f"{_RWM}.sigma_h.median_case_width_mm", ".1f"),
    ("RwConst", RWC, f"{_RWM}.constant.median_case_width_mm", ".1f"),
    ("RwRatio", RWC, f"{_RW2}.width_ratio", ".2f"),
    ("RwLo", RWC, f"{_RW2}.width_ratio_ci95.0", ".2f"),
    ("RwHi", RWC, f"{_RW2}.width_ratio_ci95.1", ".2f"),
    ("RwBetter", RWC, f"{_RW2}.cases_narrower", "int"),
    ("RwPopiCases", RWC, "popi.cases", "int"),
    ("RwPopiSpread", RWC, "popi.matched.spread.median_case_width_mm", ".1f"),
    ("RwPopiSig", RWC, "popi.matched.sigma_h.median_case_width_mm", ".1f"),
]

BRC = "results/bratsreg_equal_cost/compare.json"
_BRP = "readings.physical"
_BRH = f"{_BRP}.ranking.H1"
SPEC += [
    ("BrCases", BRC, f"{_BRH}.cases", "int"),
    ("BrDiff", BRC, f"{_BRH}.median_difference", ".3f"),
    ("BrLo", BRC, f"{_BRH}.median_difference_95.0", ".3f"),
    ("BrHi", BRC, f"{_BRH}.median_difference_95.1", ".3f"),
    ("BrBetter", BRC, f"{_BRH}.second_better_cases", "int"),
    ("BrP", BRC, f"{_BRH}.sign_test_two_sided_p", "pv"),
    ("BrErr", BRC, f"{_BRP}.median_case_mean_error_mm.offset9", ".2f"),
    ("BrErrInit", BRC, f"{_BRP}.median_case_mean_error_mm.identity", ".2f"),
]

LTB = "results/breathhold/lung250.json"
_LH1 = "combined_minus_spread"
_LH2 = "combined_minus_ice"
_LRB = "review_budget.main"
SPEC += [
    ("LtCases", LTB, "cases", "int"),
    ("LtCombRho", LTB, "median_rho.combined", ".2f"),
    ("LtSpreadRho", LTB, "median_rho.spread", ".2f"),
    ("LtIceRho", LTB, "median_rho.ice", ".2f"),
    ("LtOneDiff", LTB, f"{_LH1}.median_difference", ".3f"),
    ("LtOneLo", LTB, f"{_LH1}.median_difference_95.0", ".3f"),
    ("LtOneHi", LTB, f"{_LH1}.median_difference_95.1", ".3f"),
    ("LtOneBetter", LTB, f"{_LH1}.combined_better_cases", "int"),
    ("LtOneP", LTB, f"{_LH1}.sign_test_two_sided_p", "pv"),
    ("LtTwoDiff", LTB, f"{_LH2}.median_difference", ".3f"),
    ("LtTwoLo", LTB, f"{_LH2}.median_difference_95.0", ".3f"),
    ("LtTwoHi", LTB, f"{_LH2}.median_difference_95.1", ".3f"),
    ("LtTwoBetter", LTB, f"{_LH2}.combined_better_cases", "int"),
    ("LtTwoP", LTB, f"{_LH2}.sign_test_two_sided_p", "pv"),
    ("LtTre", LTB, "context_tre.tre.mean", ".2f"),
    ("LtTreSd", LTB, "context_tre.tre.std", ".2f"),
    ("LtTreThirty", LTB, "context_tre.tre.tre30", ".2f"),
    ("LtTreInit", LTB, "context_tre.initial_tre.mean", ".2f"),
    ("LtRbComb", LTB, f"{_LRB}.median_caught.combined", "%"),
    ("LtRbIce", LTB, f"{_LRB}.median_caught.ice", "%"),
    ("LtRbSpread", LTB, f"{_LRB}.median_caught.spread", "%"),
    ("LtSOneDiff", LTB, f"{_LRB}.combined_minus_ice.median_difference", "pp"),
    ("LtSOneLo", LTB, f"{_LRB}.combined_minus_ice.median_difference_95.0", "pp"),
    ("LtSOneHi", LTB, f"{_LRB}.combined_minus_ice.median_difference_95.1", "pp"),
    ("LtSTwoDiff", LTB, f"{_LRB}.spread_minus_ice.median_difference", "pp"),
    ("LtSTwoLo", LTB, f"{_LRB}.spread_minus_ice.median_difference_95.0", "pp"),
    ("LtSTwoHi", LTB, f"{_LRB}.spread_minus_ice.median_difference_95.1", "pp"),
    ("LtFiveDiff", LTB, "review_budget.context.5mm.combined_minus_ice.median_difference", "pp"),
    ("LtFiveLo", LTB, "review_budget.context.5mm.combined_minus_ice.median_difference_95.0", "pp"),
    ("LtFiveHi", LTB, "review_budget.context.5mm.combined_minus_ice.median_difference_95.1", "pp"),
]


# Abdomen and liver at their own elastix settings (docs/abdomen_good_registration_protocol.md):
# step 1 chose a setting on tuning cases; step 2 tested liver on held-out cases.
AG1 = "results/abdomen_good/step1.json"
LG2 = "results/abdomen_good/step2.json"
_H1 = "H1_disagreement_ranks_error"
_H2 = "H2_new_minus_lung_setting"
_H3S = "H3_combined_minus_disagreement"
_H3I = "H3_combined_minus_round_trip"
_LS = "secondary"
SPEC += [
    ("AgAbdBest", AG1, "abd.medians.par0011+affine", ".2f"),
    ("AgAbdLung", AG1, "abd.lung_setting_median_mm", ".2f"),
    ("AgAbdCases", AG1, "abd.cases", "int"),
    ("AgLivBest", AG1, "liv.medians.par0011+affine+mask", ".2f"),
    ("AgLivCases", AG1, "liv.cases", "int"),
    ("LgCases", LG2, f"{_H1}.cases", "int"),
    ("LgRho", LG2, f"{_H1}.median_rho", ".2f"),
    ("LgRhoLo", LG2, f"{_H1}.median_rho_97_5.0", ".2f"),
    ("LgRhoHi", LG2, f"{_H1}.median_rho_97_5.1", ".2f"),
    ("LgPos", LG2, f"{_H1}.positive_cases", "int"),
    ("LgP", LG2, f"{_H1}.sign_test_two_sided_p", "pv"),
    ("LgNotAssessable", LG2, f"{_H1}.not_assessable", "len"),
    ("LgPatients", LG2, "H1_by_patient_sensitivity.patients", "int"),
    ("LgPatRho", LG2, "H1_by_patient_sensitivity.median_rho", ".2f"),
    ("LgPatLo", LG2, "H1_by_patient_sensitivity.median_rho_95.0", ".2f"),
    ("LgPatHi", LG2, "H1_by_patient_sensitivity.median_rho_95.1", ".2f"),
    ("LgOneRho", LG2, "H1_other_readings.sensitivity_one_based.median_rho", ".2f"),
    ("LgZRho", LG2, "H1_other_readings.sensitivity_z_one_based.median_rho", ".2f"),
    ("LgTwoDiff", LG2, f"{_H2}.median_difference", ".2f"),
    ("LgTwoLo", LG2, f"{_H2}.median_difference_95.0", ".2f"),
    ("LgTwoHi", LG2, f"{_H2}.median_difference_95.1", ".2f"),
    ("LgTwoPos", LG2, f"{_H2}.positive_cases", "int"),
    ("LgTwoP", LG2, f"{_H2}.sign_test_two_sided_p", "pv"),
    ("LgThreeCases", LG2, f"{_H3S}.cases", "int"),
    ("LgThreeSDiff", LG2, f"{_H3S}.median_difference", ".2f"),
    ("LgThreeSLo", LG2, f"{_H3S}.median_difference_95.0", ".2f"),
    ("LgThreeSHi", LG2, f"{_H3S}.median_difference_95.1", ".2f"),
    ("LgThreeIDiff", LG2, f"{_H3I}.median_difference", ".2f"),
    ("LgThreeILo", LG2, f"{_H3I}.median_difference_95.0", ".2f"),
    ("LgThreeIHi", LG2, f"{_H3I}.median_difference_95.1", ".2f"),
    ("LgErr", LG2, f"{_LS}.median_case_mean_error_mm.after", ".2f"),
    ("LgErrInit", LG2, f"{_LS}.median_case_mean_error_mm.before", ".1f"),
    ("LgGood", LG2, f"{_LS}.rho_in_cases_at_or_under_3mm.cases", "len"),
    ("LgGoodRho", LG2, f"{_LS}.rho_in_cases_at_or_under_3mm.median_rho", ".2f"),
    ("LgGoodLo", LG2, f"{_LS}.rho_in_cases_at_or_under_3mm.median_rho_95.0", ".2f"),
    ("LgGoodHi", LG2, f"{_LS}.rho_in_cases_at_or_under_3mm.median_rho_95.1", ".2f"),
    ("LgRbSpread", LG2, f"{_LS}.review_budget.median_caught.spread", "%0"),
    ("LgRbIce", LG2, f"{_LS}.review_budget.median_caught.ice", "%0"),
    ("LgRbComb", LG2, f"{_LS}.review_budget.median_caught.combined", "%0"),
    ("LgCov", LG2, f"{_LS}.lung_fitted_90_radius.mean_case_coverage", "%"),
    ("LgCovLo", LG2, f"{_LS}.lung_fitted_90_radius.mean_case_coverage_ci95.0", "%"),
    ("LgCovHi", LG2, f"{_LS}.lung_fitted_90_radius.mean_case_coverage_ci95.1", "%"),
    ("LgCovMin", LG2, f"{_LS}.lung_fitted_90_radius.min_case_coverage", "%"),
    ("LgRadius", LG2, f"{_LS}.lung_fitted_90_radius.median_case_radius_mm", ".1f"),
]


# Abdomen held-out test with ConvexAdam (docs/abdomen_heldout_plan.md).
AH = "results/abdomen_good/heldout.json"
_AH1 = "H1_disagreement_ranks_error"
_AH2 = "H2_new_minus_lung_setting"
_ABL = "blur_only_secondary"
SPEC += [
    ("AhCases", AH, f"{_AH1}.cases", "int"),
    ("AhRho", AH, f"{_AH1}.median_rho", ".2f"),
    ("AhRhoLo", AH, f"{_AH1}.median_rho_97_5.0", ".2f"),
    ("AhRhoHi", AH, f"{_AH1}.median_rho_97_5.1", ".2f"),
    ("AhPos", AH, f"{_AH1}.positive_cases", "int"),
    ("AhP", AH, f"{_AH1}.sign_test_two_sided_p", "pv"),
    ("AhTwoCases", AH, f"{_AH2}.cases", "int"),
    ("AhTwoDiff", AH, f"{_AH2}.median_difference", ".2f"),
    ("AhTwoLo", AH, f"{_AH2}.median_difference_95.0", ".3f"),
    ("AhTwoHi", AH, f"{_AH2}.median_difference_95.1", ".2f"),
    ("AhThreeSDiff", AH, "H3_combined_minus_disagreement.median_difference", ".2f"),
    ("AhThreeSLo", AH, "H3_combined_minus_disagreement.median_difference_95.0", ".2f"),
    ("AhThreeSHi", AH, "H3_combined_minus_disagreement.median_difference_95.1", ".2f"),
    ("AhThreeIDiff", AH, "H3_combined_minus_round_trip.median_difference", ".2f"),
    ("AhThreeILo", AH, "H3_combined_minus_round_trip.median_difference_95.0", ".2f"),
    ("AhThreeIHi", AH, "H3_combined_minus_round_trip.median_difference_95.1", ".2f"),
    ("AhThreeIPos", AH, "H3_combined_minus_round_trip.positive_cases", "int"),
    ("AhErr", AH, "secondary.median_case_mean_error_mm.after", ".2f"),
    ("AhErrInit", AH, "secondary.median_case_mean_error_mm.before", ".1f"),
    ("AhGood", AH, "secondary.rho_in_cases_at_or_under_3mm.cases", "len"),
    ("AhCov", AH, "secondary.lung_fitted_90_radius.mean_case_coverage", "%"),
    ("AhCovLo", AH, "secondary.lung_fitted_90_radius.mean_case_coverage_ci95.0", "%"),
    ("AhCovHi", AH, "secondary.lung_fitted_90_radius.mean_case_coverage_ci95.1", "%"),
    ("AhBlurRho", AH, f"{_ABL}.median_rho", ".2f"),
    ("AhBlurPos", AH, f"{_ABL}.positive_cases", "int"),
    ("AhBlurDiff", AH, f"{_ABL}.planned_minus_blur.median_difference", ".2f"),
    ("AhBlurLo", AH, f"{_ABL}.planned_minus_blur.median_difference_95.0", ".2f"),
    ("AhBlurHi", AH, f"{_ABL}.planned_minus_blur.median_difference_95.1", ".2f"),
]


# Exploratory, post hoc (internal review, 24 Dec 2026): paper/miua2027/accuracy_bands.py.
BND = "results/exploratory/accuracy_bands.json"
_BP = "pooled_case_analyses"
_BL = "by_set.Lung-DIR-QA (elastix)"
_NG = "heldout_without_10mm_or_more"
_NGL = f"{_NG}.Held-out liver (elastix, own setting)"
_NGA = f"{_NG}.Held-out abdomen (ConvexAdam)"
_OSL = "heldout_other_signals.Held-out liver (elastix, own setting)"
_OSA = "heldout_other_signals.Held-out abdomen (ConvexAdam)"
SPEC += [
    ("BandUnderCases", BND, f"{_BP}.under_2mm.cases", "int"),
    ("BandUnderPos", BND, f"{_BP}.under_2mm.positive_cases", "int"),
    ("BandUnderRho", BND, f"{_BP}.under_2mm.median_rho", ".2f"),
    ("BandMidRho", BND, f"{_BP}.2_to_5mm.median_rho", ".2f"),
    ("BandLdqUnderCases", BND, f"{_BL}.under_2mm.cases", "int"),
    ("BandLdqUnderRho", BND, f"{_BL}.under_2mm.median_rho", ".2f"),
    ("BandLdqMidRho", BND, f"{_BL}.2_to_5mm.median_rho", ".2f"),
    ("NoGrossLivCases", BND, f"{_NGL}.cases", "int"),
    ("NoGrossLivRho", BND, f"{_NGL}.median_rho", ".2f"),
    ("NoGrossLivLo", BND, f"{_NGL}.median_rho_95.0", ".2f"),
    ("NoGrossLivHi", BND, f"{_NGL}.median_rho_95.1", ".2f"),
    ("NoGrossAbdCases", BND, f"{_NGA}.cases", "int"),
    ("NoGrossAbdRho", BND, f"{_NGA}.median_rho", ".2f"),
    ("NoGrossAbdLo", BND, f"{_NGA}.median_rho_95.0", ".2f"),
    ("NoGrossAbdHi", BND, f"{_NGA}.median_rho_95.1", ".2f"),
    ("OsLivResDiff", BND, f"{_OSL}.spread_minus_residual.median", ".2f"),
    ("OsLivResLo", BND, f"{_OSL}.spread_minus_residual.median_95.0", ".2f"),
    ("OsLivResHi", BND, f"{_OSL}.spread_minus_residual.median_95.1", ".2f"),
    ("OsAbdResDiff", BND, f"{_OSA}.spread_minus_residual.median", ".2f"),
    ("OsAbdResLo", BND, f"{_OSA}.spread_minus_residual.median_95.0", ".2f"),
    ("OsAbdResHi", BND, f"{_OSA}.spread_minus_residual.median_95.1", ".2f"),
    ("OsAbdResRho", BND, f"{_OSA}.residual.median_rho", ".2f"),
]


# Post hoc Holm over Table 1's sign tests (26 Dec 2026): paper/miua2027/multiplicity.py.
MTP = "results/exploratory/multiplicity.json"
SPEC += [
    ("MtTests", MTP, "tests", "int"),
    ("MtBelow", MTP, "below_alpha", "int"),
    ("MtQOneTests", MTP, "q1_tests", "int"),
    ("MtQOneBelow", MTP, "q1_below_alpha", "int"),
    ("MtDlAdj", MTP, "dirlab_rank_holm_p", ".3f"),
    ("MtBaseAdj", MTP, "base_rank_holm_p", ".3f"),
    ("MtBrAdj", MTP, "brats_holm_p", ".2f"),
    ("MtCopdAdj", MTP, "copd_holm_p", ".2f"),
    ("BrUntied", MTP, "brats_h1_counts.untied", "int"),
    ("BrTies", MTP, "brats_h1_counts.ties", "int"),
    ("BrLosses", MTP, "brats_h1_counts.losses", "int"),
]


# Perturbation-source control (truemargin PR 226): docs/perturbation_source_protocol.md.
PSC = "results/perturbation_source/compare.json"
SPEC += [
    ("PsCases", PSC, "cases_analysed", "int"),
    ("PsOffDiff", PSC, "primary.offset_only.median_difference", ".3f"),
    ("PsOffLo", PSC, "primary.offset_only.interval_97_5.0", ".3f"),
    ("PsOffHi", PSC, "primary.offset_only.interval_97_5.1", ".3f"),
    ("PsSeedDiff", PSC, "primary.seed_only.median_difference", ".3f"),
    ("PsSeedLo", PSC, "primary.seed_only.interval_97_5.0", ".3f"),
    ("PsSeedHi", PSC, "primary.seed_only.interval_97_5.1", ".3f"),
    ("PsReproCases", PSC, "reproduction_summary.cases_checked", "int"),
]


def lookup(data: Any, path: str) -> Any:
    def step(node: Any, key: str) -> Any:
        return node[int(key)] if isinstance(node, list) else node[key]

    return reduce(step, path.split("."), data)


def fmt(value: Any, spec: str) -> str:
    if value is None:
        raise ValueError("value is missing")
    if spec == "len":
        return f"{len(value):,}".replace(",", "{,}")
    if spec == "%0":
        return f"{100 * value:.0f}\\%"
    if spec == "int":
        return f"{int(value):,}".replace(",", "{,}")
    if spec == "p":
        return r"$<0.0001$" if value < 0.0001 else f"{value:.4f}"
    if spec == "pv":
        if value < 0.001:
            return r"$<$0.001"
        return f"{value:.3f}" if value < 0.01 else f"{value:.2f}"
    if spec == "pp":
        text = f"{100 * value:.1f}"
        return text.replace("-", "$-$") if text.startswith("-") else text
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
