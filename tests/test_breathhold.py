"""Breath-hold settings tuning (docs/breathhold_elastix_protocol.md), no network."""

import numpy as np
import pytest

from truemargin import breathhold as bh


def test_eight_settings_and_cost_order():
    assert len(bh.SETTINGS) == 8
    names = {s.name for s in bh.SETTINGS}
    assert "par0049" in names and "par0011+affine+mask" in names
    cheapest = min(bh.SETTINGS, key=lambda s: s.cost)
    assert cheapest.name == "par0049"
    assert bh.BY_NAME["par0011+affine"].stages == (
        "par0011_affine",
        "par0011_bspline1",
        "par0011_bspline2",
    )


def test_dev_and_test_disjoint_and_cc_by_only():
    assert not set(bh.DEV_CASES) & set(bh.TEST_CASES)
    assert len(bh.TEST_CASES) == 15 and len(bh.DEV_CASES) == 67
    for c in bh.DEV_CASES + bh.TEST_CASES:
        bh.subset(c)  # raises outside the CC-BY subsets
    for c in ("002", "008", "113", "104"):
        assert c not in bh.TEST_CASES and c not in bh.DEV_CASES


def test_selection_tie_goes_to_cheaper_setting():
    per = {f"{i:03d}": {s.name: 5.5 for s in bh.SETTINGS} for i in range(20)}
    for c in per:
        per[c]["par0011+affine+mask"] = 4.95  # better by less than 0.1 mm
        per[c]["par0049+mask"] = 4.97
    r = bh.select(per)
    assert r["chosen"] == "par0049+mask"
    for c in per:
        per[c]["par0011+affine+mask"] = 4.5
    assert bh.select(per)["chosen"] == "par0011+affine+mask"


def test_setting_failing_too_often_is_ineligible():
    per = {f"{i:03d}": {s.name: 5.0 for s in bh.SETTINGS} for i in range(20)}
    for i, c in enumerate(per):
        per[c]["par0011"] = 1.0 if i >= 3 else None  # 3 of 20 failed (15%)
    r = bh.select(per)
    assert "par0011" not in r["eligible"] and r["chosen"] != "par0011"


def test_grid_convention_recovers_a_known_shift():
    """A 1 mm blob moved by 4 voxels: pooled grid points and a constant 4 mm field agree."""
    fixed_pts = np.array([[10.0, 20.0, 30.0], [41.0, 7.0, 12.0]])
    moving_pts = fixed_pts + [4.0, 0.0, 0.0]
    pf, pm = bh.to_grid_mm(fixed_pts), bh.to_grid_mm(moving_pts)
    field = np.zeros((3, 30, 30, 30))
    field[0] = 4.0
    assert np.allclose(bh.point_errors(field, pf, pm), 0.0)
    assert np.allclose(bh.point_errors(np.zeros_like(field), pf, pm), 4.0)


def test_pool2_block_centre_matches_to_grid_mm():
    img = np.zeros((8, 8, 8), np.float32)
    img[4:6, 2:4, 6:8] = 1.0  # z 4-5, y 2-3, x 6-7 at 1 mm
    p = bh.pool2(img)
    z, y, x = np.argwhere(p == 1.0)[0]
    centre_index_xyz = np.array([6.5, 2.5, 4.5])  # centre of the 1 mm block
    assert np.allclose(bh.to_grid_mm(centre_index_xyz), np.array([x, y, z]) * bh.GRID_MM)


def test_mask_setting_requires_mask():
    pytest.importorskip("itk")
    with pytest.raises(ValueError):
        bh.register(np.zeros((4, 4, 4)), np.zeros((4, 4, 4)), bh.BY_NAME["par0049+mask"], {})


def test_warp_follows_the_field():
    img = np.zeros((6, 6, 10), np.float32)
    img[:, :, 5] = 1.0
    field = np.zeros((3, 6, 6, 10))
    field[0] = bh.GRID_MM  # x + 1 voxel
    out = bh.warp(img, field)
    assert np.allclose(out[:, :, 4], 1.0) and np.allclose(out[:, :, 5], 0.0)


def test_scale_about_centre_keeps_centre_and_enlarges():
    img = np.zeros((21, 21, 21), np.float32)
    img[10, 10, 10] = 1.0
    img[10, 10, 0:3] = 2.0
    g = bh.scale_about_centre(img, 1.05)
    assert g[10, 10, 10] == pytest.approx(1.0)
    # content near x = 2 moves outward (to a smaller x): (gM)(x) = M(10 + (x - 10) / 1.05)
    assert g[10, 10, 1] > 0 and g[10, 10, 3] < 2.0


def test_ice_field_zero_for_inverse_pair():
    fwd = np.zeros((3, 10, 10, 10))
    fwd[0] = 2.0
    rev = -fwd
    pts = np.array([[4.0, 6.0, 8.0], [10.0, 10.0, 10.0]])
    assert np.allclose(bh.ice_field(fwd, rev, pts), 0.0)
    assert np.allclose(bh.ice_field(fwd, np.zeros_like(fwd), pts), 2.0)


def test_mask_points_are_inside_mask():
    m = np.zeros((10, 10, 10), bool)
    m[2:6, 4:8, 0:4] = True
    p = bh.mask_points_mm(m, stride=1)
    assert len(p) == m.sum()
    idx = (p / bh.GRID_MM).astype(int)
    assert m[idx[:, 2], idx[:, 1], idx[:, 0]].all()
