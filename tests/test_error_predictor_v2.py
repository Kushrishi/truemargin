"""Tests for error predictor v2 (docs/error_predictor_v2_protocol.md)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "error_predictor_v2", ROOT / "scripts" / "error_predictor_v2.py"
)
assert spec is not None and spec.loader is not None
ep = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ep)


def test_frozen_choices():
    assert ep.SEED == 20261215
    assert ep.FOREST == {"n_estimators": 300, "min_samples_leaf": 20, "max_features": 0.5}
    assert ep.FEATURES == (
        "spread_mm",
        "ice_mm",
        "residual",
        "jacobian_deviation",
        "displacement_mm",
    )
    assert ep.TARGET_READINGS["abd"] == ("primary",)


def test_features_separate_within_case_and_case_level():
    rng = np.random.default_rng(0)
    raw = rng.uniform(0.1, 5.0, (50, 5))
    f = ep.features_v2(raw)
    assert f.shape == (50, 20)
    # Percentiles do not change when the whole case is scaled; case medians do.
    g = ep.features_v2(raw * 3.0)
    np.testing.assert_allclose(f[:, 5:10], g[:, 5:10])
    assert not np.allclose(f[:, 15:], g[:, 15:])
    np.testing.assert_allclose(np.median(f[:, 10:15], axis=0), 0.0, atol=1e-12)


def _record(cohort, case, rng, reading="primary", scale=1.0):
    n = 60
    err = rng.gamma(2.0, scale, n)
    noise = lambda: rng.normal(0, 0.3, n)  # noqa: E731
    values = {
        "error_mm": err.tolist(),
        "spread_mm": (0.5 * err + np.abs(noise())).tolist(),
        "ice_mm": (0.3 * err + np.abs(noise())).tolist(),
        "residual": np.abs(noise()).tolist(),
        "jacobian_deviation": np.abs(noise()).tolist(),
        "displacement_mm": (5 + noise()).tolist(),
    }
    return {
        "cohort": cohort,
        "case": case,
        "status": "complete",
        "readings": {reading: {"values": values}},
    }


def test_transfer_runs_on_synthetic_records(tmp_path):
    pytest.importorskip("sklearn")
    rng = np.random.default_rng(1)
    lung, target = tmp_path / "lung", tmp_path / "target"
    lung.mkdir()
    target.mkdir()
    for i in range(1, 7):
        r = _record("ldq", f"case{i}", rng, scale=0.5 + i / 4)
        (lung / f"ldq_case{i}.json").write_text(json.dumps(r))
    for i in range(1, 4):
        (target / f"abd_case{i}.json").write_text(json.dumps(_record("abd", f"case{i}", rng)))
    out = ep.transfer(lung, target)
    abd = out["cohorts"]["abd:primary"]
    assert abd["evaluation_cases"] == 3
    assert abd["median_v2_rho"] > 0.3
    assert out["cohorts"]["liv:primary"]["evaluation_cases"] == 0
