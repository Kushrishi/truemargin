"""Synthetic checks for the pancreatic contour geometry (no patient data)."""

import numpy as np
import pytest

from truemargin import pancreas_contour as pc


def _geom(shape=(40, 60, 60), spacing=(1.0, 1.0, 2.0), tilt_deg=0.0):
    a = np.deg2rad(tilt_deg)
    # Rotate about the column (x) axis: tilts the slice planes.
    rot = np.array([[1, 0, 0], [0, np.cos(a), -np.sin(a)], [0, np.sin(a), np.cos(a)]])
    return pc.Geometry(
        origin=np.array([-30.0, -30.0, -40.0]),
        direction=rot,
        spacing=np.array(spacing),
        shape=shape,
    )


def _circle_contours(geom, centre_ij, radius_mm, ks):
    """Circles drawn in each slice plane, in patient coordinates."""
    t = np.linspace(0, 2 * np.pi, 120, endpoint=False)
    out = []
    for k in ks:
        idx = np.column_stack(
            [
                centre_ij[0] + radius_mm / geom.spacing[0] * np.cos(t),
                centre_ij[1] + radius_mm / geom.spacing[1] * np.sin(t),
                np.full_like(t, k),
            ]
        )
        out.append(geom.to_patient(idx))
    return out


@pytest.mark.parametrize("tilt", [0.0, 1.0])
def test_rasterise_round_trip_handles_tilt(tilt):
    g = _geom(tilt_deg=tilt)
    mask = pc.rasterise(_circle_contours(g, (30, 30), 10.0, range(5, 15)), g)
    area = mask[10].sum() * g.spacing[0] * g.spacing[1]
    assert abs(area - np.pi * 100) / (np.pi * 100) < 0.05
    assert mask[4].sum() == 0 and mask[15].sum() == 0


def test_rasterise_refuses_contour_across_slices():
    g = _geom()
    poly = _circle_contours(g, (30, 30), 10.0, [10])[0]
    g_tilted = _geom(tilt_deg=10.0)
    with pytest.raises(ValueError):
        pc.rasterise([poly], g_tilted)


def test_holes_are_xored():
    g = _geom()
    outer = _circle_contours(g, (30, 30), 12.0, [10])
    inner = _circle_contours(g, (30, 30), 5.0, [10])
    m = pc.rasterise(outer + inner, g)
    assert not m[10, 30, 30] and m[10, 30, 30 + 8]


def _ball(shape, centre, r, sampling):
    zz, yy, xx = np.indices(shape)
    d2 = sum(((c - x) * s) ** 2 for c, x, s in zip((zz, yy, xx), centre, sampling, strict=True))
    return d2 <= r * r


def test_observer_distances_shifted_spheres():
    shape, s = (60, 60, 60), (1.0, 1.0, 1.0)
    roi = np.ones(shape, bool)
    roi[[0, -1], :, :] = roi[:, [0, -1], :] = roi[:, :, [0, -1]] = False
    a = _ball(shape, (30, 30, 30), 12, s)
    b = _ball(shape, (30, 30, 33), 12, s)  # 3 mm shift along one axis
    other = np.zeros(shape, bool)
    d = pc.observer_distances(a, b, other, roi, s)
    assert d.size > 0
    assert 2.0 <= pc.patient_percentile(d) <= 3.6
    same = pc.observer_distances(a, a, other, roi, s)
    assert pc.patient_percentile(same) == 0.0


def test_trimmed_roi_cut_creates_no_false_distance():
    """Both observers' organ is cut by the ROI at the same plane; the cut faces
    lie on the ROI edge, so they are trimmed and scored points exclude them."""
    shape, s = (60, 60, 60), (1.0, 1.0, 1.0)
    roi = np.zeros(shape, bool)
    roi[5:40, 5:55, 5:55] = True
    organ = _ball(shape, (40, 30, 30), 15, s) & roi
    d = pc.observer_distances(organ, organ, np.zeros(shape, bool), roi, s)
    assert d.size > 0 and d.max() == 0.0


def test_other_organ_exclusion():
    shape, s = (60, 60, 60), (1.0, 1.0, 1.0)
    roi = np.ones(shape, bool)
    a = _ball(shape, (30, 30, 30), 10, s)
    b = _ball(shape, (30, 30, 32), 10, s)
    near = _ball(shape, (30, 30, 30), 14, s) & ~_ball(shape, (30, 30, 30), 11, s)
    d_far = pc.observer_distances(a, b, np.zeros(shape, bool), roi, s)
    d_near = pc.observer_distances(a, b, near, roi, s)
    assert d_near.size == 0 < d_far.size


def test_threshold_floor_and_mean():
    rows = [
        pc.PatientT("p1", "bowel", 10, 4.0),
        pc.PatientT("p2", "bowel", 10, 5.0),
        pc.PatientT("p1", "stomach", 10, 8.0),
        pc.PatientT("p2", "stomach", 10, 6.0),
        pc.PatientT("p3", "stomach", 0, float("nan")),
    ]
    t = pc.threshold(rows)
    assert t["bowel"]["T_mm"] == 5.0
    assert t["stomach"]["T_mm"] == 7.0
    assert t["stomach"]["patients_without_points"] == 1


def test_scored_area_shrinks_with_t():
    shape, s = (60, 60, 60), (1.0, 1.0, 1.0)
    roi = _ball(shape, (30, 30, 30), 28, s)
    organ = _ball(shape, (30, 30, 30), 15, s)
    other = np.zeros(shape, bool)
    a5 = pc.scored_area_mm2(organ, other, roi, 5.0, s)
    a12 = pc.scored_area_mm2(organ, other, roi, 12.0, s)
    assert a5 > a12 > 0
    assert pc.scored_area_mm2(organ, other, roi, 14.0, s) == 0


def test_reconstruction_mask_finds_border_padding_only():
    img = np.random.default_rng(0).normal(-900, 30, (10, 40, 40)).astype(np.float32)
    zz, yy, xx = np.indices(img.shape)
    outside = (yy - 20) ** 2 + (xx - 20) ** 2 > 15**2
    img[outside] = -3024
    img[5, 20, 20] = -3024  # an inside voxel at the minimum value is kept
    fov, frac = pc.reconstruction_mask(img)
    assert fov[5, 20, 20] and not fov[0, 0, 0]
    assert abs(frac - outside.mean()) < 1e-6
