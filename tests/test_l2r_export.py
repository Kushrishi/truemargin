from __future__ import annotations

import numpy as np
import pytest

from truemargin.l2r_export import (
    RegisteredPair,
    TargetPair,
    export_field,
    l2r_points,
    l2r_tre,
    read_nifti,
    write_nifti,
)
from truemargin.open_lung import Geometry

GRID = Geometry(
    size_xyz=(30, 26, 22),
    spacing_xyz=(2.0, 2.0, 2.0),
    origin_xyz=(0.0, 0.0, 0.0),
    direction=(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
)
SHIFT = np.array([1.5, -2.0, 0.5])
LINEAR = np.array([[0.02, 0.01, 0.0], [0.0, -0.03, 0.01], [0.01, 0.0, 0.04]])
OFFSET = np.array([0.8, 1.2, -0.6])


def _linear_field() -> np.ndarray:
    """u(g) = L g + b sampled on the grid, (3, z, y, x)."""
    z, y, x = np.meshgrid(*(np.arange(n) * 2.0 for n in reversed(GRID.size_xyz)), indexing="ij")
    g = np.stack([x, y, z], axis=-1)
    u = g @ LINEAR.T + OFFSET
    return np.moveaxis(u, -1, 0)


def _index_map(spacing: float, start, flip_y: bool = False, size_y: int = 0) -> np.ndarray:
    matrix = np.eye(4)
    matrix[:3, :3] = np.diag([spacing, -spacing if flip_y else spacing, spacing])
    matrix[:3, 3] = start
    if flip_y:
        matrix[1, 3] = start[1] + spacing * (size_y - 1)
    return matrix


def _target(**kw) -> TargetPair:
    base = dict(
        fixed_name="0001",
        moving_name="0001",
        fixed_size_xyz=(20, 18, 14),
        fixed_to_lung250=_index_map(1.75, [8.0, 6.0, 5.0], flip_y=True, size_y=18),
        moving_to_lung250=_index_map(1.75, [6.5, 9.0, 4.0]),
        lung250_fixed_scan="_1",
    )
    base.update(kw)
    return TargetPair(**base)


def test_export_reproduces_the_registration_at_every_learn2reg_voxel():
    pair = RegisteredPair(_linear_field(), GRID, SHIFT, "forward")
    target = _target()
    disp = export_field(pair, target, chunk=997)
    assert disp.shape == (20, 18, 14, 3) and disp.dtype == np.float32
    idx = np.stack(np.meshgrid(*(np.arange(n) for n in disp.shape[:3]), indexing="ij"), -1)
    p = idx.reshape(-1, 3).astype(float)
    q = p @ target.fixed_to_lung250[:3, :3].T + target.fixed_to_lung250[:3, 3]
    moving_mm = q + (q @ LINEAR.T + OFFSET) + SHIFT  # grid origin is zero
    inv = np.linalg.inv(target.moving_to_lung250)
    expected = moving_mm @ inv[:3, :3].T + inv[:3, 3] - p
    np.testing.assert_allclose(disp.reshape(-1, 3), expected, atol=1e-4)


def test_learn2reg_error_matches_the_error_in_the_lung250_frame():
    pair = RegisteredPair(_linear_field(), GRID, SHIFT, "forward")
    target = _target()
    disp = export_field(pair, target)
    rng = np.random.default_rng(3)
    # Learn2Reg samples with cubic splines and mirrored edges, so keep the
    # points a few voxels inside its grid, where that is exact for this field.
    fixed = rng.uniform([16, 12, 10], [32, 28, 22], size=(40, 3))
    truth = fixed + fixed @ LINEAR.T + OFFSET + SHIFT
    moving = truth + rng.normal(0, 2.0, size=truth.shape)
    native = np.linalg.norm(pair.map_points(fixed) - moving, axis=1)
    f_idx, m_idx = l2r_points(target, fixed, moving)
    exported = l2r_tre(f_idx, m_idx, disp, (1.75, 1.75, 1.75))
    np.testing.assert_allclose(exported, native, atol=0.01)  # float32 file


def test_reverse_field_is_read_from_the_moving_scan_frame():
    # A pure shift field: reverse registration of x -> x + d + t must undo it.
    d = np.array([2.0, -1.0, 3.0])
    zeros = np.zeros((3, *reversed(GRID.size_xyz)))
    forward = RegisteredPair(zeros + d[:, None, None, None], GRID, SHIFT, "forward")
    reverse = RegisteredPair(zeros - d[:, None, None, None], GRID, SHIFT, "reverse")
    points = np.array([[10.0, 12.0, 9.0], [20.0, 15.0, 30.0]])
    np.testing.assert_allclose(reverse.map_points(forward.map_points(points)), points)


def test_wrong_direction_is_refused():
    pair = RegisteredPair(_linear_field(), GRID, SHIFT, "forward")
    with pytest.raises(ValueError, match="reverse field"):
        export_field(pair, _target(lung250_fixed_scan="_2"))


def test_field_shape_must_match_grid():
    with pytest.raises(ValueError, match="does not match grid"):
        RegisteredPair(np.zeros((3, 5, 5, 5)), GRID, SHIFT, "forward")


def test_nifti_is_read_back_as_x_y_z_3(tmp_path):
    disp = np.random.default_rng(0).normal(size=(7, 5, 4, 3)).astype(np.float32)
    path = tmp_path / "disp_0001_0001.nii.gz"
    write_nifti(disp, path, (1.75, 1.75, 1.75))
    np.testing.assert_array_equal(read_nifti(path), disp)
    nib = pytest.importorskip("nibabel")
    loaded = nib.load(str(path)).get_fdata()
    assert loaded.shape == (7, 5, 4, 3)  # the shape Learn2Reg checks
    np.testing.assert_allclose(loaded, disp, atol=1e-6)


def test_target_round_trips_through_json():
    target = _target()
    again = TargetPair.from_json(target.to_json())
    np.testing.assert_array_equal(again.fixed_to_lung250, target.fixed_to_lung250)
    assert again.file_name == "disp_0001_0001.nii.gz"


def test_index_map_is_recovered_from_images_alone():
    sitk = pytest.importorskip("SimpleITK")
    from truemargin.l2r_export import estimate_index_map

    rng = np.random.default_rng(5)
    z, y, x = np.meshgrid(np.arange(70), np.arange(80), np.arange(90), indexing="ij")
    volume = np.zeros((70, 80, 90))
    for _ in range(25):
        c = rng.uniform([10, 10, 10], [60, 70, 80])
        r = rng.uniform(3, 9)
        volume += rng.uniform(200, 800) * np.exp(
            -((z - c[0]) ** 2 + (y - c[1]) ** 2 + (x - c[2]) ** 2) / (2 * r * r)
        )
    lung = sitk.GetImageFromArray(volume.astype(np.float32))
    start = np.array([7.0, 5.0, 4.0])  # Lung250M index of the L2R first voxel
    size = (44, 48, 34)
    l2r = sitk.Resample(
        lung,
        list(size),
        sitk.Transform(),
        sitk.sitkLinear,
        tuple(start),
        (1.75,) * 3,
        (1, 0, 0, 0, 1, 0, 0, 0, 1),
        0.0,
        sitk.sitkFloat32,
    )
    l2r.SetOrigin((0.0, 0.0, 0.0))
    found = estimate_index_map(l2r, lung)
    expected = np.eye(4)
    expected[:3, :3] *= 1.75
    expected[:3, 3] = start
    corners = np.array([[0, 0, 0, 1], [43, 47, 33, 1], [20, 10, 30, 1]], dtype=float)
    error = np.abs(corners @ found["index_to_lung250"].T - corners @ expected.T)[:, :3]
    assert error.max() < 0.5
    assert found["rotation_deg"] < 0.5


def test_scan_pairing_needs_a_clear_winner():
    from truemargin.l2r_export import pick_pairing

    assert pick_pairing({"_1": (-1.6, 0.01), "_2": (-0.9, 0.2)}) == "_1"
    assert pick_pairing({"_1": (-0.9, 0.01), "_2": (-1.6, 0.02)}) == "_2"
    assert pick_pairing({"_1": (-1.0, 0.01), "_2": (-0.95, 0.02)}) is None  # too close
    assert pick_pairing({"_1": (-1.6, 2.0), "_2": (-0.9, 0.2)}) is None  # rotated
