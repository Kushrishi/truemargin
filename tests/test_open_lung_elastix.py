"""Tests for the elastix backbone study (docs/open_lung_elastix_protocol.md)."""

from __future__ import annotations

import importlib.util
import io
import json
from pathlib import Path

import numpy as np
import pytest

from truemargin import elastix_backbone as eb
from truemargin import open_lung

ROOT = Path(__file__).resolve().parents[1]

LIGHT_PARAMETERS = """
(FixedInternalImagePixelType "float")
(MovingInternalImagePixelType "float")
(FixedImageDimension 3)
(MovingImageDimension 3)
(Registration "MultiResolutionRegistration")
(FixedImagePyramid "FixedSmoothingImagePyramid")
(MovingImagePyramid "MovingSmoothingImagePyramid")
(Interpolator "BSplineInterpolator")
(Metric "AdvancedNormalizedCorrelation")
(Optimizer "AdaptiveStochasticGradientDescent")
(ResampleInterpolator "FinalBSplineInterpolator")
(Resampler "DefaultResampler")
(Transform "BSplineTransform")
(NumberOfResolutions 2)
(FinalGridSpacingInPhysicalUnits 16.0 16.0 16.0)
(MaximumNumberOfIterations 200)
(AutomaticParameterEstimation "true")
(ImageSampler "RandomCoordinate")
(NumberOfSpatialSamples 2000)
(NewSamplesEveryIteration "true")
(BSplineInterpolationOrder 1)
(FinalBSplineInterpolationOrder 3)
(DefaultPixelValue 0)
(HowToCombineTransforms "Compose")
"""


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_offsets_are_fixed_and_inside_range():
    """Fails if the pre-registered offsets, their range or the member count drift."""
    assert eb.OFFSETS_MM.shape == (eb.MEMBERS, 3) == (9, 3)
    assert np.all(np.abs(eb.OFFSETS_MM) <= eb.OFFSET_RANGE_MM)
    again = np.random.default_rng(20261214).uniform(-2.0, 2.0, size=(9, 3))
    np.testing.assert_array_equal(eb.OFFSETS_MM, again)


def test_parameter_file_hash_is_enforced(monkeypatch, tmp_path):
    """Fails if a changed parameter file would be accepted."""

    class _Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(eb.urllib.request, "urlopen", lambda *a, **k: _Response(b"(Metric x)"))
    with pytest.raises(RuntimeError, match="hash mismatch"):
        eb.fetch_parameter_file(tmp_path / "p.txt", attempts=1)
    assert not (tmp_path / "p.txt").exists()


def test_member_convention_recovers_known_translation(tmp_path):
    """Fails if the offset is added instead of removed, or components are reordered.

    The moving image is the fixed texture moved by s = (3, -2, 1) mm, so the
    true displacement of every fixed point is +s. Offsets of up to 2 mm per
    axis must not change the answer once they are removed.
    """
    pytest.importorskip("itk")
    from scipy.ndimage import gaussian_filter, shift

    rng = np.random.default_rng(0)
    base = gaussian_filter(rng.normal(size=(40, 48, 56)), 3.0)
    base = 100.0 * base / base.std()
    s = np.array([3.0, -2.0, 1.0])
    moving = shift(base, shift=(s[2] / 2, s[1] / 2, s[0] / 2), order=3, mode="nearest")
    parameters = tmp_path / "light.txt"
    parameters.write_text(LIGHT_PARAMETERS, encoding="utf-8")
    for offset in ([0.0, 0.0, 0.0], [1.5, -1.0, 0.7], [-2.0, 2.0, -2.0]):
        field = eb.register_member(
            base,
            moving,
            spacing=(2.0, 2.0, 2.0),
            parameter_file=parameters,
            offset_xyz=np.array(offset),
            random_seed=1,
        )
        assert field.shape == (3, 40, 48, 56)
        centre = np.median(field[:, 10:30, 12:36, 14:42].reshape(3, -1), axis=1)
        np.testing.assert_allclose(centre, s, atol=0.15)


def test_ensemble_summary_and_failure_rule(monkeypatch, tmp_path):
    """Fails if spread is not the baseline formula or a failed member is dropped."""
    shape = (4, 5, 6)
    calls = []

    def fake(fixed, moving, *, spacing, parameter_file, offset_xyz, random_seed):
        calls.append(random_seed)
        k = random_seed - eb.RANDOM_SEED_BASE
        field = np.zeros((3, *shape))
        field[0] = float(k)
        return field

    monkeypatch.setattr(eb, "register_member", fake)
    image = np.zeros(shape)
    result = eb.run_elastix_ensemble(
        image, image, spacing=(2.0, 2.0, 2.0), crop_diagonal_mm=100.0, parameter_file=tmp_path
    )
    assert result.complete and calls == [1000 + k for k in range(9)]
    np.testing.assert_allclose(result.u_mean[0], 4.0)
    expected_sigma = np.sqrt(np.mean((np.arange(9) - 4.0) ** 2) / 3.0)
    np.testing.assert_allclose(result.sigma, expected_sigma, rtol=1e-6)

    def failing(fixed, moving, *, spacing, parameter_file, offset_xyz, random_seed):
        if random_seed == 1004:
            raise RuntimeError("boom")
        return fake(
            fixed,
            moving,
            spacing=spacing,
            parameter_file=parameter_file,
            offset_xyz=offset_xyz,
            random_seed=random_seed,
        )

    monkeypatch.setattr(eb, "register_member", failing)
    result = eb.run_elastix_ensemble(
        image, image, spacing=(2.0, 2.0, 2.0), crop_diagonal_mm=100.0, parameter_file=tmp_path
    )
    assert not result.complete and result.u_mean is None
    assert result.member_reasons[4].startswith("registration_exception")


def _tiny_payload(sitk):
    zz, yy, xx = np.mgrid[0:14, 0:16, 0:18].astype(np.float32)
    blob = np.exp(-((xx - 9) ** 2 + (yy - 8) ** 2 + (zz - 7) ** 2) / 18.0) * 1000.0
    fixed = sitk.GetImageFromArray(blob)
    fixed.SetSpacing((2.0, 2.0, 2.0))
    moving = sitk.GetImageFromArray(np.roll(blob, 1, axis=2))
    moving.SetSpacing((2.0, 2.0, 2.0))
    geometry = open_lung.Geometry(
        size_xyz=(18, 16, 14),
        spacing_xyz=(2.0, 2.0, 2.0),
        origin_xyz=(0.0, 0.0, 0.0),
        direction=(1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0),
    )
    index = np.array(
        [[6.0, 6.0, 5.0], [9.0, 8.0, 7.0], [12.0, 10.0, 8.0], [8.0, 5.0, 6.0], [10.0, 9.0, 9.0]]
    )
    return {
        "fixed": fixed,
        "moving": moving,
        "fixed_points": {"primary": geometry.index_to_physical(index)},
        "moving_points": {"primary": geometry.index_to_physical(index + [1.0, 0.0, 0.0])},
        "prealignment": "identity",
        "files_sha256": {"synthetic": "0"},
    }


def test_register_then_score_end_to_end(monkeypatch, tmp_path):
    """Fails if the two-step flow loses a direction, a field or the hash check."""
    sitk = pytest.importorskip("SimpleITK")
    script = _load_script("open_lung_elastix_case")
    payload = _tiny_payload(sitk)
    monkeypatch.setattr(script.RUNNER, "load_popi", lambda case, workdir: payload)

    def fake(fixed, moving, *, spacing, parameter_file, offset_xyz, random_seed):
        # Shift of the moving blob relative to the fixed one along x, in mm:
        # +2 forward, -2 reverse, so a reverse step that is not swapped breaks ICE.
        weights = np.arange(fixed.shape[2], dtype=float)
        shift_mm = 2.0 * (
            np.sum(moving.sum(axis=(0, 1)) * weights) / moving.sum()
            - np.sum(fixed.sum(axis=(0, 1)) * weights) / fixed.sum()
        )
        field = np.zeros((3, *fixed.shape))
        field[0] = shift_mm + 0.01 * (random_seed - eb.RANDOM_SEED_BASE)
        return field

    monkeypatch.setattr(eb, "register_member", fake)
    fields, out, work = tmp_path / "fields", tmp_path / "out", tmp_path / "w"
    for direction in ("forward", "reverse"):
        assert (
            script.main(
                [
                    "register",
                    "--cohort",
                    "popi",
                    "--case",
                    "bl",
                    "--direction",
                    direction,
                    "--out",
                    str(fields),
                    "--workdir",
                    str(work),
                    "--parameter-file",
                    str(tmp_path),
                ]
            )
            == 0
        )
    assert (
        script.main(
            [
                "score",
                "--cohort",
                "popi",
                "--case",
                "bl",
                "--fields",
                str(fields),
                "--out",
                str(out),
                "--workdir",
                str(work),
            ]
        )
        == 0
    )
    record = json.loads((out / "popi_bl.json").read_text())
    assert record["status"] == "complete"
    values = record["readings"]["primary"]["values"]
    assert all(v is not None and v < 0.2 for v in values["error_mm"])
    np.testing.assert_allclose(values["initial_error_mm"], 2.0, atol=1e-9)
    assert all(v is not None and v > 0 for v in values["spread_mm"])
    assert all(v is not None and v < 0.2 for v in values["ice_mm"])

    # A missing reverse direction leaves ICE not assessable but keeps the record.
    only_forward = tmp_path / "only_forward"
    only_forward.mkdir()
    for suffix in ("json", "npz"):
        (only_forward / f"popi_bl_forward.{suffix}").write_bytes(
            (fields / f"popi_bl_forward.{suffix}").read_bytes()
        )
    assert (
        script.main(
            [
                "score",
                "--cohort",
                "popi",
                "--case",
                "bl",
                "--fields",
                str(only_forward),
                "--out",
                str(tmp_path / "out2"),
                "--workdir",
                str(work),
            ]
        )
        == 0
    )
    partial = json.loads((tmp_path / "out2" / "popi_bl.json").read_text())
    assert partial["status"] == "complete" and partial["reverse"]["missing"]
    assert partial["readings"]["primary"]["values"]["ice_mm"] is None

    meta_path = fields / "popi_bl_forward.json"
    meta = json.loads(meta_path.read_text())
    meta["files_sha256"] = {"synthetic": "1"}
    meta_path.write_text(json.dumps(meta))
    with pytest.raises(RuntimeError, match="different source files"):
        script.main(
            [
                "score",
                "--cohort",
                "popi",
                "--case",
                "bl",
                "--fields",
                str(fields),
                "--out",
                str(out),
                "--workdir",
                str(work),
            ]
        )


def _record(cohort, case, error, spread):
    return {
        "cohort": cohort,
        "case": case,
        "status": "complete",
        "readings": {"primary": {"values": {"error_mm": error, "spread_mm": spread}}},
    }


def test_backbone_compare_verdicts(tmp_path):
    """Fails if the sign of either paired difference or its verdict is flipped."""
    compare = _load_script("open_lung_backbone_compare")
    base_dir, elx_dir = tmp_path / "b", tmp_path / "e"
    base_dir.mkdir()
    elx_dir.mkdir()
    rng = np.random.default_rng(1)
    for case in open_lung.POPI_CASES:
        error = list(rng.uniform(1, 10, 20))
        noisy = list(rng.uniform(0, 1, 20))
        aligned = [e + 0.01 * j for j, e in enumerate(error)]
        (base_dir / f"popi_{case}.json").write_text(
            json.dumps(_record("popi", case, [e + 5.0 for e in error], noisy))
        )
        (elx_dir / f"popi_{case}.json").write_text(
            json.dumps(_record("popi", case, error, aligned))
        )
    result = compare.compare(base_dir, elx_dir)["popi"]
    assert result["paired_cases"] == 6
    assert result["accuracy_mean_error"]["verdict"] == "elastix_more_accurate"
    assert result["accuracy_mean_error"]["median_difference"] == pytest.approx(-5.0)
    assert result["accuracy_mean_error"]["elastix_better_cases"] == 6
    assert result["ranking_spread_rho"]["verdict"] == "elastix_spread_ranks_better"
    assert result["ranking_spread_rho"]["sign_test_two_sided_p"] == pytest.approx(2 / 64)
    reverse = compare.compare(elx_dir, base_dir)["popi"]
    assert reverse["accuracy_mean_error"]["verdict"] == "baseline_more_accurate"
    assert reverse["ranking_spread_rho"]["verdict"] == "baseline_spread_ranks_better"


def test_backbone_compare_undefined_rho_is_listed(tmp_path):
    """Fails if a case with fewer than four usable landmarks crashes or vanishes."""
    compare = _load_script("open_lung_backbone_compare")
    base_dir, elx_dir = tmp_path / "b", tmp_path / "e"
    base_dir.mkdir()
    elx_dir.mkdir()
    for case in open_lung.POPI_CASES:
        error = [1.0, 2.0, 3.0, 4.0, 5.0]
        spread = [0.1, 0.2, 0.3, 0.4, 0.5] if case != "bl" else [0.1, 0.2, 0.3, None, None]
        for directory in (base_dir, elx_dir):
            (directory / f"popi_{case}.json").write_text(
                json.dumps(_record("popi", case, error, spread))
            )
    result = compare.compare(base_dir, elx_dir)["popi"]
    assert result["paired_cases"] == 6
    assert result["ranking_rho_undefined_case_ids"] == ["bl"]
    assert result["ranking_spread_rho"]["cases"] == 5


def test_elastix_result_document_matches_saved_files():
    """Fails if a table in the elastix result document drifts from its result files."""
    base = ROOT / "results" / "open_lung_elastix"
    if not (base / "summary.json").exists():
        pytest.skip("no published elastix summary on this commit")
    report = _load_script("open_lung_report")
    argv = [
        str(base / "summary.json"),
        "--doc",
        str(ROOT / "docs" / "open_lung_elastix_result.md"),
        "--compare",
        str(base / "compare.json"),
        "--backbone",
        "the elastix backbone",
        "--check",
        "--no-figure",
    ]
    assert report.main(argv) == 0
