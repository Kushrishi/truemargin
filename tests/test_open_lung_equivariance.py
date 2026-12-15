"""Tests for the equivariance study (docs/open_lung_equivariance_protocol.md)."""

from __future__ import annotations

import importlib.util
import os
from pathlib import Path

import numpy as np
import pytest

from truemargin import equivariance as eq

ROOT = Path(__file__).resolve().parents[1]
SHAPE = (12, 14, 16)
SPACING = (2.0, 2.0, 2.0)


def test_frozen_settings():
    """Fails if a published setting or the seed changes."""
    assert eq.ARMS == ("translation", "bspline")
    assert eq.MEMBERS == 50
    assert eq.SEED == 20261216
    assert eq.TRANSLATION_FRACTION == 0.01
    assert eq.BSPLINE_SPACING_VOXELS == 10
    assert eq.BSPLINE_MAX_VOXELS == 12.5


def test_translation_is_constant_and_within_one_percent():
    size_xyz = np.array(SHAPE[::-1], dtype=float)
    for k in range(eq.MEMBERS):
        v = eq.perturbation("translation", k, SHAPE, SPACING)
        assert v.shape == (3, *SHAPE)
        per_axis = v.reshape(3, -1)
        assert np.ptp(per_axis, axis=1).max() == 0.0
        limit = 0.01 * size_xyz * np.asarray(SPACING)
        assert np.all(np.abs(per_axis[:, 0]) <= limit + 1e-12)


def test_bspline_is_bounded_smooth_and_deterministic():
    shape = (30, 31, 33)
    v = eq.perturbation("bspline", 3, shape, SPACING)
    again = eq.perturbation("bspline", 3, shape, SPACING)
    other = eq.perturbation("bspline", 4, shape, SPACING)
    assert np.array_equal(v, again)
    assert not np.allclose(v, other)
    assert np.abs(v).max() <= 12.5 * 2.0 + 1e-9
    # Smooth: neighbouring voxels differ far less than the amplitude.
    assert np.abs(np.diff(v, axis=3)).max() < 0.35 * np.abs(v).max()


def test_translation_image_matches_the_offset_ensemble_convention():
    """v = -d reproduces shifted(p) = moving(p - d) of the earlier uniGradICON arm."""
    from scipy.ndimage import shift as nd_shift

    rng = np.random.default_rng(0)
    moving = rng.normal(size=SHAPE)
    d = np.array([1.3, -0.7, 2.2])
    v = np.empty((3, *SHAPE))
    for axis in range(3):
        v[axis] = -d[axis]
    ours = eq.perturb_image(moving, v, SPACING)
    theirs = nd_shift(moving, shift=d[::-1] / np.asarray(SPACING)[::-1], order=1, mode="nearest")
    assert np.allclose(ours[3:-3, 3:-3, 3:-3], theirs[3:-3, 3:-3, 3:-3])


def _linear(matrix: np.ndarray, shape, spacing) -> np.ndarray:
    ident = eq.identity_mm(shape, spacing)
    return np.einsum("ij,j...->i...", matrix, ident)


def _perfect_register(true_disp_mm: np.ndarray, matrix: np.ndarray, spacing):
    """Stand-in network that knows the truth for tau(p) = (I + A) p.

    The true map is M(x) = x + a. The perturbed image's content at q is
    moving(tau(q)), so the exact answer is phi(x) = tau^-1(M(x)).
    """
    inverse = np.linalg.inv(np.eye(3) + matrix)

    def register(fixed, shifted, spacing_):
        shape = fixed.shape
        ident = eq.identity_mm(shape, spacing)
        target = ident + true_disp_mm[:, None, None, None]
        phi = np.einsum("ij,j...->i...", inverse, target)
        return phi - ident

    return register


def test_original_frame_recovers_the_true_map():
    matrix = np.array([[0.02, 0.01, 0.0], [0.0, -0.03, 0.01], [0.01, 0.0, 0.02]])
    v = _linear(matrix, SHAPE, SPACING)
    a = np.array([1.0, -2.0, 0.5])
    phi = _perfect_register(a, matrix, SPACING)(np.zeros(SHAPE), None, SPACING)
    g = eq.original_frame(phi, v, SPACING)
    inner = g[:, 2:-2, 2:-2, 2:-2].reshape(3, -1)
    assert np.allclose(inner, a[:, None], atol=1e-9)


def test_run_arm_with_a_perfect_network_has_no_spread(tmp_path):
    a = np.array([1.0, -2.0, 0.5])
    calls = {"k": 0}

    def register(fixed, shifted, spacing):
        # The exact answer for tau(p) = p + t is phi(x) = x + a - t.
        t = eq.perturbation("translation", calls["k"], fixed.shape, spacing)
        calls["k"] += 1
        return a[:, None, None, None] - t

    result = eq.run_arm(
        register,
        "translation",
        np.zeros(SHAPE),
        np.zeros(SHAPE),
        spacing=SPACING,
        crop_diagonal_mm=100.0,
        scratch=tmp_path,
        members=4,
    )
    assert result["complete"]
    assert result["member_reasons"] == ["ok"] * 4
    assert np.allclose(result["u_mean"].reshape(3, -1), a[:, None], atol=1e-5)
    assert np.allclose(result["sigma"], 0.0, atol=1e-5)


def test_run_arm_records_a_failed_member(tmp_path):
    calls = {"n": 0}

    def flaky(fixed, shifted, spacing):
        calls["n"] += 1
        if calls["n"] == 2:
            raise RuntimeError("boom")
        return np.zeros((3, *fixed.shape))

    result = eq.run_arm(
        flaky,
        "bspline",
        np.zeros(SHAPE),
        np.zeros(SHAPE),
        spacing=SPACING,
        crop_diagonal_mm=100.0,
        scratch=tmp_path,
        members=3,
    )
    assert not result["complete"]
    assert result["u_mean"] is None
    assert result["member_reasons"][1].startswith("registration_exception:RuntimeError")


def test_case_script_imports():
    spec = importlib.util.spec_from_file_location(
        "open_lung_equivariance_case", ROOT / "scripts" / "open_lung_equivariance_case.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(SystemExit):
        module.main(
            [
                "--arm",
                "translation",
                "--cohort",
                "ldq",
                "--case",
                "nope",
                "--weights",
                "w",
                "--out",
                "o",
            ]
        )


@pytest.mark.skipif(
    not os.environ.get("UNIGRADICON_WEIGHTS"), reason="set UNIGRADICON_WEIGHTS to run"
)
def test_network_translation_members_recover_known_shift():
    """Fails if a perturbation is mapped back with the wrong sign.

    The moving texture is the fixed one moved by s = (4, -2, 2) mm. After each
    translation member is mapped back to the original frame, the forward field
    is about +s whatever the member's translation.
    """
    pytest.importorskip("unigradicon")
    from scipy.ndimage import gaussian_filter, shift

    from truemargin import unigradicon_backbone as ub

    rng = np.random.default_rng(0)
    base = gaussian_filter(rng.normal(size=(80, 96, 112)), 3.0)
    base = 400.0 * base / base.std() - 300.0
    s = np.array([4.0, -2.0, 2.0])
    moving = shift(base, shift=(s[2] / 2, s[1] / 2, s[0] / 2), order=3, mode="nearest")
    register = eq.network_forward(ub.load_network(Path(os.environ["UNIGRADICON_WEIGHTS"])))
    for k in (0, 1, 2):
        v = eq.perturbation("translation", k, base.shape, (2.0, 2.0, 2.0))
        shifted = eq.perturb_image(moving, v, (2.0, 2.0, 2.0))
        phi = register(base, shifted, (2.0, 2.0, 2.0))
        g = eq.original_frame(phi, v, (2.0, 2.0, 2.0))
        centre = np.median(g[:, 20:60, 24:72, 28:84].reshape(3, -1), axis=1)
        np.testing.assert_allclose(centre, s, atol=0.4)
