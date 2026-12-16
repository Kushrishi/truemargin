"""Checks of the Ruggieri et al. (2026) sigma_h reimplementation and its LECE."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("scipy")
from truemargin import ruggieri_sigma as rs  # noqa: E402


def _phantom(shape=(24, 28, 30)):
    z, y, x = np.indices(shape, dtype=float)
    centre = np.array(shape, dtype=float)[:, None, None, None] / 2
    r = np.sqrt(
        (
            (np.stack([z, y, x]) - centre) ** 2
            / np.array([8.0, 10.0, 11.0])[:, None, None, None] ** 2
        ).sum(0)
    )
    ct = np.where(r < 1.0, 40.0, -1000.0)
    ct = ct + np.where(r < 0.5, -800.0, 0.0) + 30.0 * np.sin(x / 3.0) * (r < 1.0)
    return ct


def test_lece_zero_when_sigma_matches_bin_rmse():
    tre = np.array([1.0] * 50 + [3.0] * 50)
    sig = np.array([1.0] * 50 + [3.0] * 50)
    assert rs.compute_lece(tre, sig) == pytest.approx(0.0, abs=1e-12)
    assert rs.compute_lece(tre, 2 * sig) > 1.0


def test_fit_c_recovers_known_scale():
    rng = np.random.default_rng(0)
    raw = rng.uniform(0.2, 1.0, 4000)
    tre = np.abs(rng.normal(0.0, 3.0 * raw))  # rmse in a bin = 3 * raw
    c = rs.fit_c_grid(tre, raw)
    assert c == pytest.approx(3.0, rel=0.1)


def test_jacobian_is_one_for_zero_and_affine_for_linear_field():
    zero = np.zeros((3, 10, 11, 12))
    assert np.allclose(rs.jacobian_determinant(zero), 1.0)
    z = np.indices((10, 11, 12), dtype=float)[0]
    linear = np.zeros((3, 10, 11, 12))
    linear[0] = 0.1 * z  # dz/dz = 0.1 -> det = 1.1 in the interior
    assert np.allclose(rs.jacobian_determinant(linear)[2:-2, 2:-2, 2:-2], 1.1)


def test_body_mask_keeps_largest_component():
    ct = np.full((10, 20, 20), -1000.0)
    ct[2:8, 2:12, 2:12] = 0.0
    ct[2:4, 16:18, 16:18] = 0.0  # small separate object (couch)
    mask = rs.body_mask(ct)
    assert mask[5, 5, 5] and not mask[3, 17, 17]


def test_sigma_h_range_zero_outside_body_and_identity_field():
    ct = _phantom()
    body = rs.body_mask(ct)
    dvf = np.zeros((3, *ct.shape))
    s = rs.sigma_h(ct, ct, dvf, body, body, (2.0, 2.0, 2.0))
    assert s.shape == ct.shape
    assert np.all((s >= 0) & (s <= 1))
    assert np.all(s[~body] == 0)
    # identical images and zero field: no residual and no Jacobian change anywhere,
    # so sigma is constant inside the body (minmax of a constant is zero).
    assert np.ptp(s[body]) < 1e-9


def test_sigma_h_follows_the_published_sign_of_each_term():
    """As in the authors' code: R = 1 - residual * grad, so the residual term is
    LOWER where the warped image disagrees at edges; the Jacobian term is higher
    where the field folds or stretches."""
    ct = _phantom()
    body = rs.body_mask(ct)
    dvf = np.zeros((3, *ct.shape))
    dvf[2, :, :, 15:] = 4.0  # wrong shift on one half (mm, x component)
    res_only = rs.sigma_h(ct, ct, dvf, body, body, (2.0, 2.0, 2.0), w=1.0)
    left = res_only[:, :, 3:12][body[:, :, 3:12]].mean()
    right = res_only[:, :, 18:27][body[:, :, 18:27]].mean()
    assert right < left
    jac_only = rs.sigma_h(ct, ct, dvf, body, body, (2.0, 2.0, 2.0), w=0.0)
    edge = jac_only[:, :, 14:16][body[:, :, 14:16]].mean()
    assert edge > jac_only[:, :, 3:12][body[:, :, 3:12]].mean()


def test_kfold_is_sklearn_seed_42_partition():
    folds = rs.kfold_splits(29)
    assert len(folds) == 5
    assert sorted(np.concatenate(folds).tolist()) == list(range(29))
    model_selection = pytest.importorskip("sklearn.model_selection")
    for n in (5, 6, 21, 27, 29, 30, 37):
        expected = [
            t for _, t in model_selection.KFold(5, shuffle=True, random_state=42).split(range(n))
        ]
        assert all(np.array_equal(a, b) for a, b in zip(rs.kfold_splits(n), expected, strict=True))


def _script():
    path = Path(__file__).resolve().parents[1] / "scripts" / "ruggieri_head_to_head.py"
    spec = importlib.util.spec_from_file_location("ruggieri_head_to_head", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["ruggieri_head_to_head"] = module
    spec.loader.exec_module(module)
    return module


def test_compare_prefers_the_bar_that_tracks_error():
    h2h = _script()
    rng = np.random.default_rng(1)
    cases = []
    for _ in range(12):
        truth = rng.uniform(0.5, 4.0, 300)
        tre = np.abs(rng.normal(0.0, truth))
        cases.append(
            {
                "tre": tre,
                "sigma_h": truth / 4.0,
                "spread": rng.uniform(0.5, 4.0, 300),
                "ice": rng.uniform(0.5, 4.0, 300),
                "constant": np.ones(300),
            }
        )
    out = h2h.compare_cohort(cases)
    arms = out["arms"]
    assert (
        arms["sigma_h"]["lece_pooled_out_of_fold_mm"] < arms["spread"]["lece_pooled_out_of_fold_mm"]
    )
    assert out["difference_vs_sigma_h"]["spread"]["verdict"] == "higher_lece"
