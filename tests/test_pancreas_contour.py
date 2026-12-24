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


def _ct(shape=(40, 50, 50), spacing=(1.5, 1.5, 3.0)):
    return pc.Geometry(
        origin=np.zeros(3), direction=np.eye(3), spacing=np.array(spacing), shape=shape
    )


def _ct_ball(g, centre_mm, r):
    zz, yy, xx = np.indices(g.shape)
    pts = np.stack([xx * g.spacing[0], yy * g.spacing[1], zz * g.spacing[2]], -1)
    return np.linalg.norm(pts - np.asarray(centre_mm), axis=-1) <= r


def test_propagated_points_lie_on_surface_and_follow_field():
    g = _ct()
    ball = _ct_ball(g, (37.5, 37.5, 60.0), 15.0)
    grid = pc.make_grid(g, np.ones(g.shape, bool))
    sdf = pc.signed_distance(ball, g.sampling)
    pts = pc.propagated_points(sdf, grid, None)
    centre = np.array([37.5, 37.5, 60.0])  # analysis frame = CT frame here (lo = 0)
    r = np.linalg.norm(pts - centre, axis=1)
    assert pts.shape[0] > 200 and abs(np.median(r) - 15.0) < 1.0
    field = np.zeros((3, *grid.shape))
    field[0] = 4.0  # fixed p maps to moving p + 4 mm in x: contour appears 4 mm lower in x
    moved = pc.propagated_points(sdf, grid, field)
    r2 = np.linalg.norm(moved - (centre - [4.0, 0, 0]), axis=1)
    assert abs(np.median(r2) - 15.0) < 1.0


def test_score_points_rigid_identity_has_no_misses():
    g = _ct()
    organ = _ct_ball(g, (37.5, 37.5, 60.0), 15.0)
    voi = _ct_ball(g, (37.5, 37.5, 60.0), 34.0)
    fov = np.ones(g.shape, bool)
    maps = pc.pair_maps(organ, np.zeros(g.shape, bool), voi, fov, g.sampling)
    grid = pc.make_grid(g, np.ones(g.shape, bool))
    pts = pc.propagated_points(pc.signed_distance(organ, g.sampling), grid, None)
    s = pc.score_points(pts, maps, grid, t_mm=5.5)
    assert s["scored"].sum() > 100
    assert s["miss"].sum() == 0
    assert np.nanmedian(s["distance_mm"][s["scored"]]) < 1.6


def test_score_points_flags_large_shift_as_miss():
    g = _ct()
    organ = _ct_ball(g, (37.5, 37.5, 60.0), 12.0)
    moving = _ct_ball(g, (37.5 + 9.0, 37.5, 60.0), 12.0)
    voi = _ct_ball(g, (37.5, 37.5, 60.0), 40.0)
    maps = pc.pair_maps(organ, np.zeros(g.shape, bool), voi, np.ones(g.shape, bool), g.sampling)
    grid = pc.make_grid(g, np.ones(g.shape, bool))
    pts = pc.propagated_points(pc.signed_distance(moving, g.sampling), grid, None)
    s = pc.score_points(pts, maps, grid, t_mm=5.5)
    assert s["miss"].sum() > 0 and (~s["miss"] & s["scored"]).sum() > 0


def test_weighted_auroc_and_ties():
    score = np.array([1.0, 2.0, 3.0, 4.0])
    assert pc.weighted_auroc(score, np.array([False, False, True, True])) == 1.0
    assert pc.weighted_auroc(np.ones(4), np.array([False, True, False, True])) == 0.5
    assert np.isnan(pc.weighted_auroc(score, np.zeros(4, bool)))


def test_stratum_eligibility_needs_one_cm2_each():
    scored = np.ones(60, bool)
    miss = np.zeros(60, bool)
    miss[:25] = True
    assert pc.stratum_eligible(miss, scored)
    miss[:] = False
    miss[:24] = True
    assert not pc.stratum_eligible(miss, scored)
