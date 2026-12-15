"""Tests for the learned-versus-constant addendum (docs/learned_vs_constant_protocol.md)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "learned_vs_constant", ROOT / "scripts" / "learned_vs_constant.py"
)
assert spec is not None and spec.loader is not None
lvc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lvc)


def test_frozen_constants():
    assert (lvc.LEVEL, lvc.GROUPS, lvc.TAIL, lvc.COVERAGE_GUARD) == (0.90, 5, 0.20, 0.02)


def test_conformal_quantile_covers_exchangeable_data():
    """Fails if the finite-sample rank is wrong: coverage of a fresh point must be >= 90%."""
    rng = np.random.default_rng(1)
    hits = []
    for _ in range(4000):
        x = rng.exponential(size=20)
        hits.append(x[-1] <= lvc.conformal_quantile(x[:-1]))
    assert np.mean(hits) >= 0.895


def test_naurc_ends():
    error = np.arange(1.0, 11.0)
    assert lvc.naurc(error, error) == 0.0
    assert lvc.naurc(np.ones(10), error) == 1.0
    assert lvc.naurc(-error, error) > 1.0


def test_grouped_bar_is_sharper_when_spread_tracks_error():
    """Fails if the bars are mixed up: with error proportional to spread and case-level
    scale changes, the spread bars must be narrower than a constant at similar coverage."""
    rng = np.random.default_rng(2)
    data = {}
    for k in range(12):
        s = rng.lognormal(0.0, 0.6, 200) * rng.uniform(0.5, 3.0)
        data[f"c{k}"] = (s * np.abs(rng.normal(1.0, 0.3, 200)), s)
    out = lvc.score_cohort(data)
    primary = out["primary_log_mean_radius_ratio_grouped_to_constant"]
    assert primary["verdict"] == "grouped_sharper"
    assert abs(out["pooled_coverage"]["grouped"] - 0.9) < 0.05


def test_frozen_development_numbers_match_the_records():
    lung = ROOT / "results" / "open_lung_elastix" / "cases"
    frozen = json.loads((ROOT / "results" / "learned_vs_constant" / "development.json").read_text())
    again = lvc.run(lung, lvc.LUNG_READINGS, frozen["protocol"])
    assert json.loads(json.dumps(again)) == frozen
