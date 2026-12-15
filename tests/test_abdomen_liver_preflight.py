"""Synthetic checks for the abdomen and liver format preflight."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

SPEC = importlib.util.spec_from_file_location(
    "abdomen_liver_preflight",
    Path(__file__).resolve().parents[1] / "scripts" / "abdomen_liver_preflight.py",
)
assert SPEC is not None and SPEC.loader is not None
pre = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pre)


def test_case_number_reads_common_names() -> None:
    assert pre.case_number("nifti/Case07_image1.nii.gz") == 7
    assert pre.case_number("Dataset/case_12/landmarks2.txt") == 12
    assert pre.case_number("README.txt") is None


def test_array_and_row_relation_recover_a_lung_style_layout() -> None:
    rng = np.random.default_rng(0)
    nii = rng.normal(size=(4, 5, 6))
    perm, flips = (1, 0, 2), (True, True, False)
    mat = np.transpose(nii, perm)
    for axis, flip in enumerate(flips):
        if flip:
            mat = np.flip(mat, axis=axis)
    matches = pre.array_relation(mat, nii)
    assert any(m["perm"] == list(perm) and m["flips"] == list(flips) for m in matches)
    zero_based = rng.uniform(0, 3, size=(7, 3))
    mat_rows = np.zeros_like(zero_based)
    for axis in range(3):
        target = perm[axis]
        mat_rows[:, axis] = (
            mat.shape[axis] - zero_based[:, target] if flips[axis] else zero_based[:, target] + 1
        )
    match = {"perm": list(perm), "flips": list(flips)}
    relation = pre.row_relation(mat_rows, zero_based, mat.shape, match)
    assert np.allclose(relation["median_offset_xyz"], 0.0)
    assert np.allclose(relation["max_spread_xyz"], 0.0)


def test_pair_files_matches_image_and_landmark_numbers() -> None:
    images = ["n/Case3_image1.nii.gz", "n/Case3_image2.nii.gz"]
    texts = ["n/Case3_landmarks2.txt", "n/Case3_landmarks1.txt"]
    assert pre.pair_files(images, texts) == [
        ("n/Case3_image2.nii.gz", "n/Case3_landmarks2.txt"),
        ("n/Case3_image1.nii.gz", "n/Case3_landmarks1.txt"),
    ]


def test_intensity_reading_prefers_the_bright_points() -> None:
    sitk = pytest.importorskip("SimpleITK")

    array = np.zeros((8, 8, 8), dtype=np.float32)
    array[4, 3, 2] = 100.0  # z, y, x
    image = sitk.GetImageFromArray(array)
    rows = np.array([[2.0, 3.0, 4.0]])  # zero-based x, y, z
    values = pre.intensity_at(image, rows)
    assert values["txt_as_zero_based"] == 100.0
    assert values["txt_one_based"] < 100.0


def test_array_relation_allows_a_constant_intensity_offset() -> None:
    rng = np.random.default_rng(1)
    nii = rng.normal(size=(3, 4, 5))
    mat = np.flip(nii, axis=0) + 1024.0
    matches = pre.array_relation(mat, nii)
    assert len(matches) == 1
    assert matches[0]["flips"] == [True, False, False]
    assert abs(matches[0]["intensity_offset"] + 1024.0) < 1e-9


def test_nearest_summary_counts_close_points() -> None:
    reference = np.array([[0.0, 0.0, 0.0], [10.0, 0.0, 0.0]])
    points = np.array([[0.5, 0.0, 0.0], [10.0, 3.0, 0.0]])
    summary = pre.nearest_summary(points, reference)
    assert summary["within_1mm"] == 1
    assert summary["within_2mm"] == 1
    assert summary["points"] == 2


def test_best_correlation_finds_flips_under_clipping() -> None:
    rng = np.random.default_rng(2)
    nii = rng.normal(size=(6, 6, 4))
    mat = np.clip(np.flip(nii, axis=1), -1.5, None) * 2.0 + 7.0
    best = pre.best_correlation(mat, nii)
    assert best is not None
    assert best["perm"] == [0, 1, 2]
    assert best["flips"] == [False, True, False]
    assert best["correlation"] > 0.95
