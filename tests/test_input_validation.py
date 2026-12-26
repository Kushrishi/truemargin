"""Public entry points reject unusable input with a clear ValueError."""

import numpy as np
import pytest

from truemargin import calibration, ensemble, registration


def _no_registration(monkeypatch):
    def fail(*args, **kwargs):
        raise AssertionError("registration must not run on invalid input")

    monkeypatch.setattr(ensemble, "baseline_bspline_registration", fail)


@pytest.mark.parametrize(
    "fixed, moving, spacing, message",
    [
        (np.ones(8), np.ones(8), None, "2-D or 3-D"),
        (np.ones((2, 2, 2, 2)), np.ones((2, 2, 2, 2)), None, "2-D or 3-D"),
        (np.ones((8, 8)), np.ones((4, 4, 4)), None, "same number of dimensions"),
        (np.full((8, 8), np.nan), np.ones((8, 8)), None, "fixed contains NaN"),
        (np.ones((8, 8)), np.full((8, 8), np.inf), None, "moving contains NaN"),
        (np.ones((8, 8)), np.ones((8, 8)), (1.0, 1.0, 1.0), "one value per image dimension"),
        (np.ones((8, 8)), np.ones((8, 8)), (1.0, 0.0), "finite and positive"),
    ],
)
def test_validate_image_pair(fixed, moving, spacing, message):
    with pytest.raises(ValueError, match=message):
        registration.validate_image_pair(fixed, moving, spacing)


def test_valid_pairs_pass():
    registration.validate_image_pair(np.ones((4, 5)), np.ones((6, 7)), (0.5, 2.0))
    registration.validate_image_pair(np.ones((2, 3, 4)), np.ones((2, 3, 4)))


def test_ensemble_entry_points_validate_before_registering(monkeypatch):
    _no_registration(monkeypatch)
    bad = np.full((8, 8), np.nan)
    with pytest.raises(ValueError, match="NaN"):
        ensemble.ensemble_uncertainty(bad, np.ones((8, 8)), n=2)
    with pytest.raises(ValueError, match="NaN"):
        registration.ensemble_uncertainty(bad, np.ones((8, 8)), n=2)
    with pytest.raises(ValueError, match="NaN"):
        registration.baseline_bspline_registration(bad, np.ones((8, 8)))


@pytest.mark.parametrize("p", [0.0, 1.0, -0.1, 2.0, float("nan")])
def test_coverage_radius_rejects_levels_outside_0_1(p):
    with pytest.raises(ValueError, match="between 0 and 1"):
        calibration.coverage_radius(np.ones(3), p)


def test_coverage_radius_unchanged_for_valid_levels():
    sigma = np.array([0.5, 1.0, 2.0])
    np.testing.assert_array_equal(
        calibration.coverage_radius(sigma, 0.9), sigma * np.sqrt(-2.0 * np.log(1.0 - 0.9))
    )


def test_displacement_error_names_the_shapes():
    with pytest.raises(ValueError, match=r"\(2, 4, 4\) and \(2, 5, 5\)"):
        calibration.displacement_error(np.zeros((2, 4, 4)), np.zeros((2, 5, 5)))
    # Broadcasting that worked before still works.
    out = calibration.displacement_error(np.ones((2, 4, 4)), np.zeros((2, 1, 1)))
    np.testing.assert_allclose(out, np.sqrt(2.0))


@pytest.mark.parametrize("flat", ["fixed", "moving"])
def test_constant_image_is_explained(flat):
    images = {name: np.random.default_rng(0).random((16, 16)) for name in ("fixed", "moving")}
    images[flat] = np.zeros((16, 16))
    with pytest.raises(ValueError, match=f"{flat} has the same value everywhere"):
        registration.baseline_bspline_registration(**images, mesh_size=3, max_iterations=2)


def test_simpleitk_image_is_explained():
    sitk = pytest.importorskip("SimpleITK")
    image = sitk.GetImageFromArray(np.random.default_rng(0).random((16, 16)))
    with pytest.raises(ValueError, match="GetArrayFromImage"):
        registration.validate_image_pair(image, image)
