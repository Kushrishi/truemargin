"""Tests for scripts/open_lung_calibration_compare.py."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def _load():
    path = ROOT / "scripts" / "open_lung_calibration_compare.py"
    spec = importlib.util.spec_from_file_location("open_lung_calibration_compare", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cc = _load()


def test_lece_is_zero_when_each_bin_is_calibrated():
    # One bin at sigma 1.1 whose errors have RMS exactly 1.1.
    errors = [1.1, 1.1, 1.1]
    assert cc.lece(errors, [1.1, 1.1, 1.1]) == 0.0


def test_lece_detects_overconfidence():
    # Same errors, error bar half as large: LECE equals the gap.
    assert math.isclose(cc.lece([2.0, 2.0], [1.0, 1.0]), 1.0)


def test_lece_weights_bins_by_size():
    # Bin A (3 points) calibrated, bin B (1 point) off by 1 mm: LECE = 1/4.
    value = cc.lece([0.5, 0.5, 0.5, 3.0], [0.5, 0.5, 0.5, 2.0])
    assert math.isclose(value, 0.25)


def test_maxwell_likelihood_peaks_at_the_true_scale():
    rng = np.random.default_rng(0)
    vec = rng.normal(scale=2.0, size=(20000, 3))
    dist = np.linalg.norm(vec, axis=1)
    true_rms = math.sqrt(3) * 2.0
    best = max(
        [0.5, 0.8, 1.0, 1.25, 2.0],
        key=lambda k: cc.maxwell_loglik(dist, np.full(dist.size, k * true_rms)),
    )
    assert best == 1.0


def test_fit_scale_recovers_a_known_factor():
    pts = [{"error": 3.0 * s, "spread": s, "constant": 1.0} for s in np.linspace(0.5, 4.0, 400)]
    f = cc.fit_scale(pts, "spread")
    assert 2.7 < f < 3.3


def test_popi_folds_are_round_robin():
    rows = cc.load_cases(cc.BACKBONES["unigradicon"], "popi")
    folds = sorted(r["fold"] for r in rows)
    assert folds == [0, 0, 1, 2, 3, 4]


def test_summary_reproduces_for_popi():
    """Fails if the committed summary drifts from the code or the case records."""
    saved = json.loads((ROOT / cc.OUT_DIR / "summary.json").read_text())
    for backbone in ("elastix", "unigradicon"):
        cases = cc.load_cases(cc.BACKBONES[backbone], "popi")
        fresh = cc.evaluate(cases)["signals"]["spread"]
        stored = saved["results"][f"{backbone}_popi"]["all_cases"]["signals"]["spread"]
        assert math.isclose(fresh["heldout_lece_mm"], stored["heldout_lece_mm"], rel_tol=1e-9)
        assert (
            fresh["cases_loglik_better_than_constant"]
            == stored["cases_loglik_better_than_constant"]
        )
