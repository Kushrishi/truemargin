"""Tests for the closure test (docs/closure_test_protocol.md)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("closure_test", ROOT / "scripts" / "closure_test.py")
assert spec is not None and spec.loader is not None
ct = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ct)


def test_frozen_constants():
    assert (ct.ALPHA, ct.POWER, ct.DOF) == (0.001, 0.80, 3)
    assert abs(ct.critical_value() - 16.266) < 1e-3
    assert abs(ct.lambda0() - 21.545) < 1e-2


def test_false_alarm_rate_under_the_claim():
    """Fails if the variance model or critical value is wrong: with c ~ N(0, 2 sigma^2 I),
    about 0.1% of landmarks are flagged."""
    rng = np.random.default_rng(0)
    sigma = rng.uniform(0.5, 3.0, 400_000)
    c = np.linalg.norm(rng.normal(size=(len(sigma), 3)) * np.sqrt(2) * sigma[:, None], axis=1)
    rate = np.mean(ct.statistic(c, sigma) > ct.critical_value())
    assert 0.0007 < rate < 0.0013


def test_frozen_development_numbers_match_the_records():
    lung = ROOT / "results" / "open_lung_elastix" / "cases"
    frozen = json.loads((ROOT / "results" / "closure_test" / "development.json").read_text())
    again = ct.develop(lung)
    assert again["share_threshold"] == frozen["share_threshold"]
    assert again["radius_factor"] == frozen["radius_factor"]


def test_youden_threshold():
    share = np.array([0.0, 0.1, 0.3, 0.5])
    large = np.array([False, False, True, True])
    assert ct.youden_threshold(share, large) == 0.3
    assert ct.youden_threshold(share, np.zeros(4, bool)) is None
