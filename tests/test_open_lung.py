"""Synthetic checks for the open lung-CT landmark protocol.

Each test is written so a specific coordinate or analysis fault makes it fail;
the fault is named in the test's docstring. No dataset is read.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from truemargin import open_lung

ROOT = Path(__file__).resolve().parents[1]


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


IDENTITY = (1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0)


def test_geometry_round_trip_and_centre():
    """Fails if index/physical conversion drops spacing, origin or direction."""
    flip_xy = (-1.0, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 1.0)
    geometry = open_lung.Geometry((10, 20, 5), (0.5, 0.7, 2.0), (3.0, -4.0, 1.0), flip_xy)
    index = np.array([[0.0, 0.0, 0.0], [9.0, 19.0, 4.0], [2.5, 3.25, 1.5]])
    physical = geometry.index_to_physical(index)
    np.testing.assert_allclose(physical[0], [3.0, -4.0, 1.0])
    np.testing.assert_allclose(physical[1], [3.0 - 4.5, -4.0 - 13.3, 9.0])
    np.testing.assert_allclose(geometry.physical_to_index(physical), index, atol=1e-12)
    np.testing.assert_allclose(geometry.centre_physical(), [3.0 - 2.25, -4.0 - 6.65, 5.0])


def test_geometry_rejects_bad_direction_and_analysis_grid_requires_identity():
    with pytest.raises(ValueError):
        open_lung.Geometry((2, 2, 2), (1, 1, 1), (0, 0, 0), (2.0, 0, 0, 0, 1, 0, 0, 0, 1))
    rotated = open_lung.Geometry(
        (2, 2, 2), (1, 1, 1), (0, 0, 0), (0.0, 1.0, 0, 1.0, 0.0, 0, 0, 0, 1)
    )
    with pytest.raises(ValueError):
        open_lung.analysis_geometry(rotated)


def test_analysis_grid_covers_fixed_extent_at_two_mm():
    """Fails if the 2 mm grid overruns the fixed voxel lattice or ignores its origin."""
    fixed = open_lung.Geometry(
        (512, 512, 141), (0.976562, 0.976562, 2.0), (-250, -250, -164.5), IDENTITY
    )
    grid = open_lung.analysis_geometry(fixed)
    assert grid.spacing_xyz == (2.0, 2.0, 2.0)
    assert grid.origin_xyz == (-250.0, -250.0, -164.5)
    assert grid.size_xyz == (250, 250, 141)
    last = (np.asarray(grid.size_xyz) - 1) * 2.0
    assert np.all(last <= (np.asarray(fixed.size_xyz) - 1) * np.asarray(fixed.spacing_xyz) + 1e-9)


def test_ldq_txt_rule_matches_verified_mat_nifti_relation():
    """Fails if the z one-based correction is dropped or applied to x/y.

    The dataset's .mat arrays equal the NIfTI voxel arrays with the first two axes
    swapped and both reversed (checked on case 3 voxel data), and its txt rows equal
    (I - c, J - r, s) for one-based .mat rows (r, c, s). This test rebuilds both
    representations from one random volume and requires the txt rule to land on the
    same voxel value as the one-based .mat index.
    """
    rng = np.random.default_rng(0)
    nii_ijk = rng.normal(size=(7, 5, 6))
    size_i, size_j, _ = nii_ijk.shape
    mat = np.flip(np.flip(np.transpose(nii_ijk, (1, 0, 2)), 0), 1)
    rows = np.array([[r, c, s] for r in range(1, 6) for c in range(1, 8) for s in range(1, 7)])
    txt = np.column_stack([size_i - rows[:, 1], size_j - rows[:, 0], rows[:, 2]]).astype(float)
    index = open_lung.ldq_txt_to_index(txt).astype(int)
    from_mat = mat[rows[:, 0] - 1, rows[:, 1] - 1, rows[:, 2] - 1]
    from_nii = nii_ijk[index[:, 0], index[:, 1], index[:, 2]]
    np.testing.assert_array_equal(from_mat, from_nii)
    sensitivity = open_lung.ldq_txt_to_index_sensitivity(txt)
    np.testing.assert_allclose(sensitivity - index, np.tile([0.0, 0.0, 1.0], (len(txt), 1)))


def test_popi_reader_accepts_mixed_whitespace_and_rejects_wrong_width():
    points = open_lung.read_popi_points("1.5 -2 3\n4\t5\t-6.25\n\n")
    np.testing.assert_allclose(points, [[1.5, -2.0, 3.0], [4.0, 5.0, -6.25]])
    with pytest.raises(ValueError):
        open_lung.read_popi_points("1 2 3 4\n")
    with pytest.raises(ValueError):
        open_lung.read_popi_points("1 2\n3 4 5\n")


def _constant_field(shape_zyx, vector_xyz):
    field = np.zeros((3, *shape_zyx))
    for axis in range(3):
        field[axis] = vector_xyz[axis]
    return field


def test_landmark_error_is_zero_for_exact_translation_with_prealignment():
    """Fails if grid_to_moving_source forgets the grid origin or the pre-alignment."""
    fixed = open_lung.Geometry((40, 30, 20), (1.0, 1.0, 2.0), (-20.0, 5.0, -100.0), IDENTITY)
    grid = open_lung.analysis_geometry(fixed)
    shape_zyx = grid.size_xyz[::-1]
    translation = np.array([7.0, -3.0, 11.0])
    shift = np.array([2.0, -1.5, 4.0])
    u = _constant_field(shape_zyx, shift)
    sigma = np.full(shape_zyx, 0.25)
    fixed_source = np.array([[-10.0, 12.0, -90.0], [0.0, 20.0, -80.0], [5.0, 15.0, -70.0]])
    grid_points = open_lung.source_to_grid(fixed_source, grid)
    assert open_lung.landmarks_inside(grid_points, grid).all()
    moving_source = fixed_source + shift + translation
    out = open_lung.landmark_outcomes(
        u_mean=u,
        sigma=sigma,
        fixed_points_grid=grid_points,
        moving_points_source=moving_source,
        grid=grid,
        translation_xyz=translation,
    )
    np.testing.assert_allclose(out["error_mm"], 0.0, atol=1e-9)
    np.testing.assert_allclose(out["initial_error_mm"], np.linalg.norm(shift), atol=1e-9)
    np.testing.assert_allclose(out["spread_mm"], 0.25)
    np.testing.assert_allclose(out["displacement_mm"], np.linalg.norm(shift))
    wrong = open_lung.landmark_outcomes(
        u_mean=u,
        sigma=sigma,
        fixed_points_grid=grid_points,
        moving_points_source=moving_source,
        grid=grid,
        translation_xyz=np.zeros(3),
    )
    assert np.all(wrong["error_mm"] > 1.0)


def test_resample_translation_convention_matches_grid_to_moving_source():
    """Fails if SimpleITK's resampling direction disagrees with the outcome mapping.

    A bright voxel at a known moving-source position must appear, after resampling
    with the centre translation, at the grid point whose mapped source position is
    that bright voxel.
    """
    sitk = pytest.importorskip("SimpleITK")
    fixed_geometry = open_lung.Geometry((30, 30, 30), (2.0, 2.0, 2.0), (0.0, 0.0, 0.0), IDENTITY)
    moving_array = np.zeros((20, 24, 26), dtype=np.float32)  # z, y, x
    moving_array[10, 12, 9] = 1000.0
    moving = sitk.GetImageFromArray(moving_array)
    moving.SetSpacing((2.0, 2.0, 2.0))
    moving.SetOrigin((100.0, -50.0, 7.0))
    moving_geometry = open_lung.Geometry(
        tuple(moving.GetSize()), moving.GetSpacing(), moving.GetOrigin(), IDENTITY
    )
    grid = open_lung.analysis_geometry(fixed_geometry)
    translation = open_lung.centre_translation(fixed_geometry, moving_geometry)
    resampled = sitk.GetArrayFromImage(open_lung.resample_to_grid(moving, grid, translation, 0.0))
    peak_zyx = np.unravel_index(np.argmax(resampled), resampled.shape)
    peak_grid = np.array(peak_zyx[::-1], dtype=float) * 2.0
    mapped = open_lung.grid_to_moving_source(peak_grid[None, :], grid, translation)[0]
    bright_source = moving_geometry.index_to_physical(np.array([[9.0, 12.0, 10.0]]))[0]
    np.testing.assert_allclose(mapped, bright_source, atol=1e-6)


def test_normalized_aurc_anchors():
    """Fails if AURC is not 0 for the oracle, 1 for an uninformative score, >1 reversed."""
    error = np.array([0.5, 1.0, 2.0, 4.0, 8.0])
    assert open_lung.normalized_aurc(error, error) == pytest.approx(0.0)
    assert open_lung.normalized_aurc(error, np.zeros_like(error)) == pytest.approx(1.0)
    assert open_lung.normalized_aurc(error, -error) > 1.0


def test_case_metrics_blind_spot_rule():
    """Fails if the high-error/low-score rule uses the wrong quartile or direction."""
    error = np.arange(1.0, 9.0)
    score = error.copy()
    score[-1] = 0.0  # the largest error now has the lowest score
    metrics = open_lung.case_metrics(error, score)
    assert metrics["blind_spots"] == 1
    assert metrics["rho"] is not None and metrics["rho"] < 1.0
    perfect = open_lung.case_metrics(error, error)
    assert perfect["blind_spots"] == 0 and perfect["rho"] == pytest.approx(1.0)
    moderate = error.copy()
    moderate[3] = 0.0  # a below-upper-quartile error gets the lowest score
    assert open_lung.case_metrics(error, moderate)["blind_spots"] == 0
    constant = open_lung.case_metrics(error, np.ones_like(error))
    assert constant["status"] == "undefined" and constant["rho"] is None


def _case(spread_rho, others):
    signals = {
        "spread": {"rho": spread_rho, "normalized_aurc": 0.5, "blind_spots": 1, "landmarks": 10}
    }
    for name in open_lung.COMPARATORS:
        signals[name] = {
            "rho": others.get(name),
            "normalized_aurc": 0.6,
            "blind_spots": 2,
            "landmarks": 10,
        }
    return {"status": "complete", "signals": signals}


def test_cohort_summary_counts_failures_and_verdicts():
    """Fails if an incomplete case is dropped silently or verdict signs are flipped."""
    ids = ("a", "b", "c", "d", "e", "f")
    displacement = dict(zip(ids[:5], (0.5, 0.7, 0.4, 0.8, 0.6), strict=True))
    cases = {
        c: _case(
            0.6, {"ice": 0.1, "residual": 0.9, "jacobian": None, "displacement": displacement[c]}
        )
        for c in ids[:5]
    }
    cases["f"] = {"status": "target_incomplete"}
    summary = open_lung.cohort_summary(cases, ids)
    assert summary["assessable_cases"] == 5
    assert summary["not_assessable_case_ids"] == ["f"]
    assert summary["status"] == "complete_with_exclusions"
    assert summary["spread_positive_cases"] == 5
    assert summary["spread_sign_test_one_sided_p"] == pytest.approx(1 / 32)
    comparators = summary["comparators"]
    assert comparators["ice"]["verdict"] == "spread_better"
    assert comparators["residual"]["verdict"] == "comparator_better"
    assert comparators["jacobian"]["verdict"] == "not_assessable"
    assert comparators["displacement"]["verdict"] == "no_established_difference"
    low, high = comparators["displacement"]["spread_minus_comparator_95"]
    assert low < 0 < high
    with pytest.raises(ValueError):
        open_lung.cohort_summary({c: cases[c] for c in ids[:5]}, ids)


def test_analysis_script_end_to_end_on_synthetic_records(tmp_path):
    """Fails if the analysis reads the wrong field, ignores a reading, or drops a case."""
    analyze = _load_script("open_lung_analyze")
    rng = np.random.default_rng(1)

    def reading(signal_quality: float):
        error = rng.gamma(2.0, 2.0, size=60)
        noise = rng.normal(size=60)
        spread = signal_quality * error + noise
        ice = rng.normal(size=60)
        ice[0] = np.nan
        return {
            "landmarks_total": 61,
            "landmarks_outside_grid": 1,
            "values": {
                "error_mm": error.tolist(),
                "initial_error_mm": (error + 5).tolist(),
                "spread_mm": np.abs(spread).tolist(),
                "displacement_mm": np.abs(noise).tolist(),
                "residual": np.abs(noise).tolist(),
                "jacobian_deviation": np.abs(noise).tolist(),
                "ice_mm": [None if np.isnan(v) else float(abs(v)) for v in ice],
            },
            "failures": {"jacobian": None, "ice": None},
        }

    cases_dir = tmp_path / "cases"
    cases_dir.mkdir()
    for case in open_lung.POPI_CASES:
        record = {
            "cohort": "popi",
            "case": case,
            "status": "complete",
            "readings": {"primary": reading(3.0)},
        }
        (cases_dir / f"popi_{case}.json").write_text(json.dumps(record))
    for case in open_lung.LDQ_CASES[:-1]:
        record = {
            "cohort": "ldq",
            "case": case,
            "status": "complete",
            "readings": {"primary": reading(3.0), "sensitivity_all_zero_based": reading(0.0)},
        }
        (cases_dir / f"ldq_{case}.json").write_text(json.dumps(record))
    summary = analyze.analyse(cases_dir)
    popi = summary["cohorts"]["popi"]["primary"]["summary"]
    assert popi["assessable_cases"] == 6 and popi["spread_median_rho"] > 0.5
    ldq = summary["cohorts"]["ldq"]
    assert ldq["missing_records"] == ["case30"]
    assert ldq["primary"]["summary"]["assessable_cases"] == 29
    assert ldq["sensitivity_all_zero_based"]["summary"]["spread_median_rho"] < 0.4
    ice_case = ldq["primary"]["cases"]["case1"]["signals"]["ice"]
    assert ice_case["landmarks_undefined"] == 1 and ice_case["landmarks"] == 59
    calib = ldq["calibration"]["spread"]
    assert calib["status"] == "complete" and calib["evaluation_cases_used"] == 14
    assert 0.0 <= calib["90"]["mean_case_coverage"] <= 1.0


@pytest.mark.parametrize("cohort", ["popi", "ldq"])
def test_run_case_end_to_end_on_tiny_synthetic_pair(cohort, monkeypatch, tmp_path):
    """Fails if the runner mis-wires grids, readings, comparators or JSON output."""
    sitk = pytest.importorskip("SimpleITK")
    runner = _load_script("open_lung_run_case")
    zz, yy, xx = np.mgrid[0:14, 0:16, 0:18].astype(np.float32)
    blob = np.exp(-((xx - 9) ** 2 + (yy - 8) ** 2 + (zz - 7) ** 2) / 18.0) * 1000.0
    fixed = sitk.GetImageFromArray(blob)
    fixed.SetSpacing((2.0, 2.0, 2.0))
    fixed.SetOrigin((-10.0, 4.0, 30.0))
    moving = sitk.GetImageFromArray(np.roll(blob, 1, axis=2))
    moving.SetSpacing((2.0, 2.0, 2.0))
    moving.SetOrigin((-10.0, 4.0, 30.0) if cohort == "popi" else (50.0, 60.0, 70.0))
    fixed_geometry = runner._geometry(fixed)
    index = np.array(
        [[6.0, 6.0, 5.0], [9.0, 8.0, 7.0], [12.0, 10.0, 8.0], [8.0, 5.0, 6.0], [10.0, 9.0, 9.0]]
    )
    fixed_points = fixed_geometry.index_to_physical(index)
    moving_points = runner._geometry(moving).index_to_physical(index + [1.0, 0.0, 0.0])
    readings = ["primary"] + (["sensitivity_all_zero_based"] if cohort == "ldq" else [])
    payload = {
        "fixed": fixed,
        "moving": moving,
        "fixed_points": {name: fixed_points for name in readings},
        "moving_points": {name: moving_points for name in readings},
        "prealignment": "identity" if cohort == "popi" else "geometric_centre_translation",
        "files_sha256": {"synthetic": "0"},
    }
    monkeypatch.setattr(runner, "load_popi", lambda case, workdir: payload)
    monkeypatch.setattr(runner, "load_ldq", lambda case, workdir: payload)
    case = open_lung.POPI_CASES[0] if cohort == "popi" else open_lung.LDQ_CASES[0]
    out = tmp_path / "out"
    assert (
        runner.main(
            [
                "--cohort",
                cohort,
                "--case",
                case,
                "--out",
                str(out),
                "--workdir",
                str(tmp_path / "w"),
            ]
        )
        == 0
    )
    record = json.loads((out / f"{cohort}_{case}.json").read_text())
    assert record["status"] == "complete" and record["forward"]["complete"]
    assert set(record["readings"]) == set(readings)
    values = record["readings"]["primary"]["values"]
    assert len(values["error_mm"]) == 5
    np.testing.assert_allclose(values["initial_error_mm"], 2.0, atol=1e-9)
    assert all(v is not None and v >= 0 for v in values["spread_mm"])
    assert record["readings"]["primary"]["landmarks_outside_grid"] == 0
    if cohort == "ldq":
        assert record["translation_xyz_mm"] == [60.0, 56.0, 40.0]


def test_result_document_matches_saved_summary():
    """Fails if a table in the result document drifts from results/open_lung/summary.json."""
    summary = ROOT / "results" / "open_lung" / "summary.json"
    if not summary.exists():
        pytest.skip("no published open lung summary on this commit")
    report = _load_script("open_lung_report")
    assert report.main([str(summary), "--check", "--no-figure"]) == 0
