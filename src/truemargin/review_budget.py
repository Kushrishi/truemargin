"""Fixed review budget (secondary analysis, ``docs/breathhold_elastix_protocol.md``).

A reader can check only some landmarks. In each case the ``BUDGET`` share of
landmarks with the highest signal is "reviewed". The outcome is the share of the
case's large errors (error above ``THRESHOLD_MM``) that fall in that reviewed set.
Higher is better. Ties in a signal are broken by landmark order, so the reviewed
set is deterministic.

Signals: the combined score (``combined_ranker.score``), ensemble disagreement
(spread) and the round-trip check (ICE). Cost is part of the reading: spread
uses the nine forward registrations, ICE and the combined score use those plus
nine reverse registrations.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from truemargin import combined_ranker as cr
from truemargin import open_lung

BUDGET = 0.10
THRESHOLD_MM = 3.0
CONTEXT_THRESHOLDS_MM = (2.0, 5.0)


def reviewed(signal: np.ndarray, budget: float = BUDGET) -> np.ndarray:
    """Indices of the ``ceil(budget * n)`` landmarks with the highest signal."""
    s = np.asarray(signal, dtype=np.float64)
    if s.ndim != 1 or s.size == 0 or not np.isfinite(s).all():
        raise ValueError("signal must be a finite non-empty vector")
    if not 0.0 < budget <= 1.0:
        raise ValueError("budget must be in (0, 1]")
    count = max(1, math.ceil(budget * s.size))
    order = np.lexsort((np.arange(s.size), -s))  # descending signal, then index
    return order[:count]


def caught(signal: np.ndarray, error: np.ndarray, threshold: float, budget: float = BUDGET):
    """Share of landmarks with error above ``threshold`` inside the reviewed set,
    or ``None`` when the case has no such landmark."""
    e = np.asarray(error, dtype=np.float64)
    large = e > threshold
    if not large.any():
        return None
    return float(large[reviewed(signal, budget)].sum() / large.sum())


def _paired(diff: list[float]) -> dict[str, Any]:
    from scipy.stats import binomtest

    array = np.asarray(diff, dtype=np.float64)
    better = int((array > 0).sum())
    nonzero = int((array != 0).sum())
    low, high = open_lung.bootstrap_median_interval(array)
    return {
        "cases": int(array.size),
        "first_better_cases": better,
        "median_difference": float(np.median(array)),
        "median_difference_95": [low, high],
        "sign_test_two_sided_p": float(binomtest(better, nonzero).pvalue) if nonzero else None,
        "better": bool(low > 0),
    }


def evaluate_threshold(
    cases: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]], threshold: float
) -> dict[str, Any]:
    """``cases``: label -> (error, spread, ICE), as ``combined_ranker.load_cases``."""
    per_case: dict[str, dict[str, Any]] = {}
    no_large: list[str] = []
    for label, (e, s, i) in sorted(cases.items()):
        row = {
            "combined": caught(cr.score(s, i), e, threshold),
            "spread": caught(s, e, threshold),
            "ice": caught(i, e, threshold),
            "large_errors": int((np.asarray(e) > threshold).sum()),
            "landmarks": int(np.asarray(e).size),
        }
        if row["combined"] is None:
            no_large.append(label)
            continue
        per_case[label] = row
    out: dict[str, Any] = {
        "threshold_mm": threshold,
        "budget": BUDGET,
        "cases": len(per_case),
        "cases_without_large_error": no_large,
        "per_case": per_case,
    }
    if not per_case:
        out["status"] = "not_assessable"
        return out
    rows = list(per_case.values())
    out["status"] = "complete"
    out["median_caught"] = {
        k: float(np.median([r[k] for r in rows])) for k in ("combined", "spread", "ice")
    }
    if len(rows) >= 2:
        out["combined_minus_ice"] = _paired([r["combined"] - r["ice"] for r in rows])
        out["spread_minus_ice"] = _paired([r["spread"] - r["ice"] for r in rows])
    return out


def evaluate(cases: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]) -> dict[str, Any]:
    return {
        "role": "secondary; added after the landmark file was opened for the loader "
        "check, before any landmark error was computed",
        "registrations_per_case": {"spread": 9, "ice": 18, "combined": 18},
        "main": evaluate_threshold(cases, THRESHOLD_MM),
        "context": {f"{t:g}mm": evaluate_threshold(cases, t) for t in CONTEXT_THRESHOLDS_MM},
    }
