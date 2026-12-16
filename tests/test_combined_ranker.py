"""Tests for the combined ranker (docs/combined_ranker_protocol.md)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from truemargin import combined_ranker as cr

ROOT = Path(__file__).resolve().parents[1]


def _script():
    spec = importlib.util.spec_from_file_location(
        "combined_ranker_script", ROOT / "scripts" / "combined_ranker.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_frozen_weight_and_grid():
    assert cr.WEIGHT == 0.4
    assert cr.GRID[0] == 0.0 and cr.GRID[-1] == 1.0 and len(cr.GRID) == 21


def test_score_ends_are_the_single_signals():
    rng = np.random.default_rng(0)
    s, i = rng.random(50), rng.random(50)
    from scipy.stats import rankdata

    assert np.allclose(cr.score(s, i, 1.0), rankdata(s) / 50)
    assert np.allclose(cr.score(s, i, 0.0), rankdata(i) / 50)
    with pytest.raises(ValueError):
        cr.score(s, i[:10])
    with pytest.raises(ValueError):
        cr.score(np.r_[s[:-1], np.nan], i)


def test_score_ignores_scale():
    rng = np.random.default_rng(1)
    s, i = rng.random(40), rng.random(40)
    assert np.allclose(cr.score(s, i), cr.score(s * 100 + 3, np.exp(i)))


def test_fit_finds_a_mix_when_each_signal_sees_half_the_error():
    rng = np.random.default_rng(2)
    cases = []
    for _ in range(12):
        a, b = rng.random(200), rng.random(200)
        error = a + b
        cases.append((error, a + rng.normal(0, 0.2, 200), b + rng.normal(0, 0.2, 200)))
    assert 0.3 <= cr.fit_weight(cases) <= 0.7


def test_fit_record_matches_frozen_weight():
    """Fails if the lung records or the fitting rule change the weight."""
    record = json.loads((ROOT / "results" / "combined_ranker" / "fit.json").read_text())
    assert record["weight"] == record["frozen_weight"] == cr.WEIGHT
    module = _script()
    ldq = module.load_cases(module.LDQ, "ldq_*.json")
    assert len(ldq) == record["ldq_in_sample"]["cases"]
    assert cr.fit_weight(list(ldq.values())) == cr.WEIGHT


def test_evaluate_reads_only_the_interval(tmp_path):
    module = _script()
    rng = np.random.default_rng(3)
    for k in range(10):
        a, b = rng.random(300), rng.random(300)
        values = {
            "error_mm": list(a + b),
            "spread_mm": list(a + rng.normal(0, 0.1, 300)),
            "ice_mm": list(b + rng.normal(0, 0.1, 300)),
        }
        record = {
            "cohort": "copd",
            "case": f"case{k}",
            "status": "complete",
            "readings": {"primary": {"values": values}},
        }
        (tmp_path / f"copd_case{k}.json").write_text(json.dumps(record))
    out = module.evaluate(module.load_cases(tmp_path))
    assert out["cases"] == 10
    assert out["combined_minus_ice"]["verdict"] == "combined_ranks_better"
    assert out["combined_minus_spread"]["verdict"] == "combined_ranks_better"


def test_cases_without_ice_are_left_out(tmp_path):
    module = _script()
    values = {"error_mm": [1.0] * 5, "spread_mm": [1.0] * 5, "ice_mm": None}
    record = {
        "cohort": "x",
        "case": "a",
        "status": "complete",
        "readings": {"primary": {"values": values}},
    }
    (tmp_path / "x_a.json").write_text(json.dumps(record))
    assert module.load_cases(tmp_path) == {}
