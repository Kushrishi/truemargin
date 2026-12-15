"""Tests for the abdomen and liver study (docs/abdomen_liver_elastix_protocol.md)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from truemargin import open_abdomen, open_lung

ROOT = Path(__file__).resolve().parents[1]


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_case_rule_needs_both_images_and_both_landmark_files() -> None:
    names = [
        "nifti_format/case1_img1.nii.gz",
        "nifti_format/case1_img2.nii.gz",
        "nifti_format/case1_landmarks1.txt",
        "nifti_format/case1_landmarks2.txt",
        "nifti_format/case1_flagged_landmarks1.txt",
        "nifti_format/case10_img1.nii.gz",
        "nifti_format/case10_img2.nii.gz",
        "nifti_format/case10_landmarks1.txt",
        "nifti_format/case10_landmarks2.txt",
        "nifti_format/case2_img1.nii.gz",
        "nifti_format/case2_landmarks1.txt",
        "nifti_format/case2_landmarks2.txt",
        "matlab_format/case3_img1.mat",
    ]
    assert open_abdomen.cases_from_listing("abd", names) == ["case1", "case10"]
    liver = ["Dataset/case4_img1.nii", "Dataset/case4_img2.nii"]
    liver += ["Dataset/case4_landmarks1.txt", "Dataset/case4_landmarks2.txt"]
    assert open_abdomen.cases_from_listing("liv", liver) == ["case4"]
    assert open_abdomen.cases_from_listing("abd", liver) == []


def test_rows_and_readings() -> None:
    rows, skipped = open_abdomen.read_rows("x y z\n1 2 3\n4,5,6\n\n")
    assert skipped == 1
    np.testing.assert_array_equal(rows, [[1, 2, 3], [4, 5, 6]])
    one_based = open_abdomen.READINGS["liv"]["sensitivity_one_based"]
    shifted = open_abdomen.rows_to_index(rows, one_based)
    np.testing.assert_array_equal(shifted, [[0, 1, 2], [3, 4, 5]])
    np.testing.assert_array_equal(
        open_abdomen.rows_to_index(rows, open_abdomen.READINGS["abd"]["primary"]), rows
    )
    with pytest.raises(ValueError):
        open_abdomen.read_rows("1 2 3\n1 2\n")
    assert set(open_abdomen.READINGS["abd"]) == {"primary"}
    assert open_abdomen.url("abd").endswith("/14362785/files/nifti_format.zip/content")
    assert open_abdomen.url("liv").endswith("/13738577/files/Dataset.zip/content")


def test_identity_frame_keeps_distances_and_allows_the_grid() -> None:
    sitk = pytest.importorskip("SimpleITK")
    image = sitk.Image(20, 30, 10, sitk.sitkFloat32)
    image.SetSpacing((0.8, 0.8, 2.5))
    image.SetDirection((-1.0, 0.0, 0.0, 0.0, -1.0, 0.0, 0.0, 0.0, 1.0))
    image.SetOrigin((150.0, 120.0, -40.0))
    index = np.array([[1.0, 2.0, 3.0], [10.0, 20.0, 7.0]])

    def physical(img) -> np.ndarray:
        return np.array([img.TransformContinuousIndexToPhysicalPoint(tuple(p)) for p in index])

    before = physical(image)
    source = open_abdomen.identity_frame(image)
    after = physical(image)
    assert source["direction"][0] == -1.0
    assert image.GetDirection() == open_abdomen.IDENTITY
    np.testing.assert_allclose(
        np.linalg.norm(before[0] - before[1]), np.linalg.norm(after[0] - after[1])
    )
    runner = _script("open_lung_run_case")
    geometry = runner._geometry(image)
    open_lung.analysis_geometry(geometry)  # must not raise once the direction is identity
    assert runner.case_allowed("abd", "case7") and runner.case_allowed("liv", "case40")
    assert not runner.case_allowed("abd", "bl") and not runner.case_allowed("ldq", "case99")


def _record(cohort: str, case: str, readings: dict[str, float], rng) -> dict:
    out = {}
    for reading, scale in readings.items():
        spread = rng.uniform(0.5, 2.0, 40)
        error = np.abs(rng.normal(0.0, spread * scale))
        out[reading] = {
            "landmarks_total": 40,
            "landmarks_outside_grid": 0,
            "values": {
                "error_mm": error.tolist(),
                "initial_error_mm": (error + 5).tolist(),
                "spread_mm": spread.tolist(),
                "ice_mm": (spread * 0.5).tolist(),
                "displacement_mm": (spread * 3).tolist(),
                "residual": spread.tolist(),
                "jacobian_deviation": spread.tolist(),
            },
        }
    return {"cohort": cohort, "case": case, "status": "complete", "readings": out}


def test_transfer_and_analysis_on_synthetic_records(tmp_path: Path) -> None:
    rng = np.random.default_rng(1)
    lung, target = tmp_path / "lung", tmp_path / "target"
    lung.mkdir()
    target.mkdir()
    for n in range(1, 31):
        rec = _record("ldq", f"case{n}", {"primary": 1.0}, rng)
        (lung / f"ldq_case{n}.json").write_text(json.dumps(rec))
    liv_readings = dict.fromkeys(open_abdomen.READINGS["liv"], 1.0)
    for n in range(1, 13):
        (target / f"abd_case{n}.json").write_text(
            json.dumps(_record("abd", f"case{n}", {"primary": 1.0}, rng))
        )
        (target / f"liv_case{n}.json").write_text(
            json.dumps(_record("liv", f"case{n}", liv_readings, rng))
        )
    transfer = _script("abdomen_liver_transfer").analyse(lung, target)
    spread = transfer["transfer"]["abd_primary"]["spread"]["90"]
    assert spread["cases"] == 12
    # Same error model on both sides: the lung radius should cover close to 90%.
    assert 0.8 <= spread["mean_case_coverage"] <= 0.98
    low, high = spread["mean_case_coverage_ci95"]
    assert low <= spread["mean_case_coverage"] <= high
    assert set(transfer["transfer"]) == {
        "abd_primary",
        "liv_primary",
        "liv_sensitivity_one_based",
        "liv_sensitivity_z_one_based",
    }
    assert "constant" in transfer["transfer"]["liv_primary"]
    assert transfer["in_domain_reference"]["abd_primary"]["spread"]["90"]["cases"] == 6

    # A target whose errors are twice as large must show the coverage drop.
    shifted = tmp_path / "shifted"
    shifted.mkdir()
    for n in range(1, 13):
        (shifted / f"abd_case{n}.json").write_text(
            json.dumps(_record("abd", f"case{n}", {"primary": 2.0}, rng))
        )
    worse = _script("abdomen_liver_transfer").analyse(lung, shifted)
    assert worse["transfer"]["abd_primary"]["spread"]["90"]["mean_case_coverage"] < 0.8

    analyze = _script("open_lung_analyze")
    cohorts = {"abd": tuple(f"case{n}" for n in range(1, 13)), "liv": ("case1", "case2")}
    summary = analyze.analyse(target, cohorts, "docs/abdomen_liver_elastix_protocol.md")
    assert set(summary["cohorts"]) == {"abd", "liv"}
    assert "sensitivity_one_based" in summary["cohorts"]["liv"]
    assert "calibration" not in summary["cohorts"]["abd"]
