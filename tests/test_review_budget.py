"""Tests for the fixed review budget (docs/breathhold_elastix_protocol.md)."""

from __future__ import annotations

import numpy as np
import pytest

from truemargin import review_budget as rb


def test_reviewed_takes_the_top_share_and_breaks_ties_by_order():
    signal = np.array([1.0, 5.0, 5.0, 0.0, 3.0, 2.0, 4.0, 0.5, 0.1, 0.2, 0.3])
    # ceil(0.10 * 11) = 2 landmarks: the two 5.0 values, lower index first.
    assert list(rb.reviewed(signal)) == [1, 2]
    assert list(rb.reviewed(signal, budget=0.3)) == [1, 2, 6, 4]


def test_reviewed_rejects_bad_input():
    with pytest.raises(ValueError):
        rb.reviewed(np.array([1.0, np.nan]))
    with pytest.raises(ValueError):
        rb.reviewed(np.array([1.0]), budget=0.0)


def test_caught_counts_large_errors_in_the_reviewed_set():
    error = np.array([4.0, 0.5, 6.0, 1.0, 0.2, 0.3, 0.1, 3.5, 0.4, 0.6])
    perfect = error.copy()
    assert rb.caught(perfect, error, 3.0) == pytest.approx(1 / 3)  # 1 slot, 3 large
    blind = -error
    assert rb.caught(blind, error, 3.0) == 0.0
    assert rb.caught(perfect, error, 10.0) is None


def test_evaluate_reports_the_main_threshold_and_skips_cases_without_large_error():
    rng = np.random.default_rng(0)
    cases = {}
    for k in range(6):
        e = rng.gamma(2.0, 1.5, size=100)
        s = e + rng.normal(0, 1.0, size=100)  # informative spread
        i = rng.normal(0, 1.0, size=100)  # uninformative ICE
        cases[f"lung250:{k}"] = (e, s, i)
    cases["lung250:flat"] = (np.full(50, 0.5), np.arange(50.0), np.arange(50.0))
    out = rb.evaluate(cases)
    main = out["main"]
    assert main["threshold_mm"] == 3.0 and main["budget"] == 0.10
    assert main["cases"] == 6
    assert main["cases_without_large_error"] == ["lung250:flat"]
    assert main["median_caught"]["spread"] > main["median_caught"]["ice"]
    assert main["spread_minus_ice"]["first_better_cases"] == 6
    assert set(out["context"]) == {"2mm", "5mm"}
    assert out["registrations_per_case"] == {"spread": 9, "ice": 18, "combined": 18}
