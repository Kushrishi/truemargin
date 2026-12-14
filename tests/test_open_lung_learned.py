"""Tests for the learned-methods study (docs/open_lung_learned_protocol.md)."""

from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path

import numpy as np
import pytest

from truemargin import open_lung
from truemargin import unigradicon_backbone as ub

ROOT = Path(__file__).resolve().parents[1]


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_hu_shift_rule():
    """Fails if the frozen intensity rule changes."""
    assert ub.hu_shift(0.0) == -1024.0
    assert ub.hu_shift(24.0) == -1024.0
    assert ub.hu_shift(-1024.0) == 0.0
    assert ub.hu_shift(-1.0) == 0.0


def test_offsets_shared_with_elastix_study():
    from truemargin import elastix_backbone as eb

    np.testing.assert_array_equal(ub.OFFSETS_MM, eb.OFFSETS_MM)
    assert ub.MEMBERS == 9


def test_weights_hash_is_enforced(tmp_path):
    bad = tmp_path / "w.trch"
    bad.write_bytes(b"not the weights")
    with pytest.raises(RuntimeError, match="hash mismatch"):
        ub.check_weights(bad)


@pytest.mark.skipif(
    not os.environ.get("UNIGRADICON_WEIGHTS"), reason="set UNIGRADICON_WEIGHTS to run"
)
def test_network_convention_recovers_known_translation():
    """Fails if an offset is applied with the wrong sign, or a direction is swapped.

    The moving texture is the fixed one moved by s = (4, -2, 2) mm, so the
    forward field is about +s and the reverse field about -s, whatever offset
    a member starts from.
    """
    pytest.importorskip("unigradicon")
    from scipy.ndimage import gaussian_filter, shift

    rng = np.random.default_rng(0)
    base = gaussian_filter(rng.normal(size=(80, 96, 112)), 3.0)
    base = 400.0 * base / base.std() - 300.0
    s = np.array([4.0, -2.0, 2.0])
    moving = shift(base, shift=(s[2] / 2, s[1] / 2, s[0] / 2), order=3, mode="nearest")
    net = ub.load_network(Path(os.environ["UNIGRADICON_WEIGHTS"]))
    for offset in ([0.0, 0.0, 0.0], [1.5, -1.0, 0.7], [-2.0, 2.0, -2.0]):
        forward, reverse = ub.register_member(
            net, base, moving, spacing=(2.0, 2.0, 2.0), offset_xyz=np.array(offset)
        )
        centre_f = np.median(forward[:, 20:60, 24:72, 28:84].reshape(3, -1), axis=1)
        centre_r = np.median(reverse[:, 20:60, 24:72, 28:84].reshape(3, -1), axis=1)
        np.testing.assert_allclose(centre_f, s, atol=0.4)
        np.testing.assert_allclose(centre_r, -s, atol=0.4)


def test_ensemble_directions_and_failure_rule(monkeypatch):
    """Fails if directions are mixed up, spread is not the baseline formula, or failures vanish."""
    shape = (4, 5, 6)
    offsets = []

    def fake(net, fixed, moving, *, spacing, offset_xyz):
        k = len(offsets)
        offsets.append(np.asarray(offset_xyz))
        forward = np.zeros((3, *shape))
        forward[0] = 2.0 + 0.1 * k
        return forward, -forward

    monkeypatch.setattr(ub, "register_member", fake)
    image = np.zeros(shape)
    forward, reverse, seconds = ub.run_unigradicon_ensemble(
        None, image, image, spacing=(2.0, 2.0, 2.0), crop_diagonal_mm=100.0
    )
    assert forward.complete and reverse.complete and len(seconds) == 9
    np.testing.assert_array_equal(np.stack(offsets), ub.OFFSETS_MM)
    np.testing.assert_allclose(forward.u_mean[0], 2.4, rtol=1e-6)
    np.testing.assert_allclose(reverse.u_mean[0], -2.4, rtol=1e-6)
    expected = np.sqrt(np.mean((0.1 * np.arange(9) - 0.4) ** 2) / 3.0)
    np.testing.assert_allclose(forward.sigma, expected, rtol=1e-5)

    calls = {"n": 0}

    def failing(net, fixed, moving, *, spacing, offset_xyz):
        calls["n"] += 1
        if calls["n"] == 5:
            raise RuntimeError("boom")
        forward = np.zeros((3, *shape))
        forward[0] = 2.0
        return forward, -forward

    monkeypatch.setattr(ub, "register_member", failing)
    forward, reverse, _ = ub.run_unigradicon_ensemble(
        None, image, image, spacing=(2.0, 2.0, 2.0), crop_diagonal_mm=100.0
    )
    assert not forward.complete and not reverse.complete
    assert any(r.startswith("registration_exception") for r in forward.member_reasons)


def test_case_script_end_to_end(monkeypatch, tmp_path):
    """Fails if the case script loses ICE, misapplies the HU rule, or mis-wires scoring."""
    sitk = pytest.importorskip("SimpleITK")
    script = _load_script("open_lung_unigradicon_case")
    zz, yy, xx = np.mgrid[0:14, 0:16, 0:18].astype(np.float32)
    blob = np.exp(-((xx - 9) ** 2 + (yy - 8) ** 2 + (zz - 7) ** 2) / 18.0) * 1000.0
    fixed = sitk.GetImageFromArray(blob)
    fixed.SetSpacing((2.0, 2.0, 2.0))
    moving = sitk.GetImageFromArray(np.roll(blob, 1, axis=2))
    moving.SetSpacing((2.0, 2.0, 2.0))
    geometry = script.RUNNER._geometry(fixed)
    index = np.array(
        [[6.0, 6.0, 5.0], [9.0, 8.0, 7.0], [12.0, 10.0, 8.0], [8.0, 5.0, 6.0], [10.0, 9.0, 9.0]]
    )
    payload = {
        "fixed": fixed,
        "moving": moving,
        "fixed_points": {"primary": geometry.index_to_physical(index)},
        "moving_points": {"primary": geometry.index_to_physical(index + [1.0, 0.0, 0.0])},
        "prealignment": "identity",
        "files_sha256": {"synthetic": "0"},
    }
    monkeypatch.setattr(script.RUNNER, "load_popi", lambda case, workdir: payload)
    seen_minimum = []
    seen_moving_minimum = []

    def fake(net, fixed_hu, moving_hu, *, spacing, offset_xyz):
        seen_minimum.append(float(fixed_hu.min()))
        seen_moving_minimum.append(float(moving_hu.min()))
        forward = np.zeros((3, *fixed_hu.shape))
        forward[0] = 2.0 + 0.01 * len(seen_minimum)
        return forward, -forward

    monkeypatch.setattr(script.ub, "register_member", fake)
    record = script.run("popi", "bl", None, tmp_path / "w")
    assert record["status"] == "complete"
    assert record["backbone"]["hu_shift"] == {"fixed": -1024.0, "moving": -1024.0}
    assert min(seen_minimum) < -1000.0 and min(seen_moving_minimum) < -1000.0
    # The residual comparator reads the unshifted intensities (as in earlier studies).
    assert record["fill_values"]["fixed"] >= 0.0 and record["fill_values"]["moving"] >= 0.0
    assert max(v for v in record["readings"]["primary"]["values"]["residual"]) < 1000.0
    values = record["readings"]["primary"]["values"]
    assert all(v is not None and v < 0.2 for v in values["error_mm"])
    assert all(v is not None and v < 0.2 for v in values["ice_mm"])
    assert all(v is not None and v > 0 for v in values["spread_mm"])


def _synthetic_records(directory: Path, rng: np.random.Generator, informative: str) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    cases = [("ldq", c) for c in open_lung.LDQ_CASES] + [("popi", c) for c in open_lung.POPI_CASES]
    for cohort, case in cases:
        n = 120
        signal = rng.uniform(0.5, 5.0, n)
        noise = rng.uniform(0.5, 5.0, n)
        error = signal + 0.3 * rng.normal(size=n) ** 2
        if informative == "jacobian":
            spread, ice, jac = noise, rng.uniform(0, 1, n), signal
        else:
            spread, ice, jac = signal, rng.uniform(0, 1, n), noise
        values = {
            "error_mm": list(error),
            "spread_mm": list(spread),
            "ice_mm": list(ice),
            "residual": list(rng.uniform(0, 1, n)),
            "jacobian_deviation": list(jac),
            "displacement_mm": list(rng.uniform(0, 1, n)),
        }
        record = {
            "cohort": cohort,
            "case": case,
            "status": "complete",
            "readings": {"primary": {"values": values}},
        }
        (directory / f"{cohort}_{case}.json").write_text(json.dumps(record))


def test_learned_predictor_uses_held_out_cases_and_beats_weak_signals(tmp_path):
    """Fails if evaluation cases leak into training or the comparison signs flip.

    The error is carried by the Jacobian feature, not by spread or ICE, so a
    forest trained on odd Lung-DIR-QA cases must rank even cases better than
    spread and ICE and beat the constant predictor.
    """
    pytest.importorskip("sklearn")
    learned = _load_script("open_lung_learned_predictor")
    _synthetic_records(tmp_path / "r", np.random.default_rng(3), "jacobian")
    result = learned.evaluate(tmp_path / "r")
    assert result["training_cases"] == [f"case{i}" for i in range(1, 31, 2)]
    ldq = result["cohorts"]["ldq"]
    assert set(ldq["cases"]) == {f"case{i}" for i in range(2, 31, 2)}
    assert not set(ldq["cases"]) & set(result["training_cases"])
    assert ldq["learned_minus_spread_rho"]["verdict"] == "learned_better"
    assert ldq["learned_minus_ice_rho"]["verdict"] == "learned_better"
    assert ldq["learned_minus_constant_mae_mm"]["verdict"] == "learned_better"
    assert result["cohorts"]["popi"]["evaluation_cases"] == len(open_lung.POPI_CASES)


def test_learned_predictor_cannot_beat_a_perfect_spread(tmp_path):
    """Fails if the verdict says 'learned better' when spread already orders error exactly."""
    pytest.importorskip("sklearn")
    learned = _load_script("open_lung_learned_predictor")
    _synthetic_records(tmp_path / "r", np.random.default_rng(4), "spread")
    result = learned.evaluate(tmp_path / "r")
    assert result["cohorts"]["ldq"]["learned_minus_spread_rho"]["verdict"] != "learned_better"


def test_compare_names_label_keys(tmp_path):
    compare = _load_script("open_lung_backbone_compare")
    for name in ("a", "b"):
        (tmp_path / name).mkdir()
    rng = np.random.default_rng(5)
    for case in open_lung.POPI_CASES:
        error = list(rng.uniform(1, 10, 20))
        spread = list(rng.uniform(0, 1, 20))
        for name, shift in (("a", 3.0), ("b", 0.0)):
            record = {
                "cohort": "popi",
                "case": case,
                "status": "complete",
                "readings": {
                    "primary": {
                        "values": {"error_mm": [e + shift for e in error], "spread_mm": spread}
                    }
                },
            }
            (tmp_path / name / f"popi_{case}.json").write_text(json.dumps(record))
    result = compare.compare(tmp_path / "a", tmp_path / "b", ("elastix", "unigradicon"))["popi"]
    assert result["accuracy_mean_error"]["verdict"] == "unigradicon_more_accurate"
    assert result["accuracy_mean_error"]["unigradicon_better_cases"] == 6
    assert "elastix_mean_error_mm" in result["cases"]["bl"]


def test_field_formulas_with_a_non_uniform_transform(monkeypatch):
    """Fails if the reverse field is read on the wrong lattice or an offset sign flips.

    The registration call is replaced by two scaling transforms, so the true
    fields differ from point to point: forward u(x) = 1.1 x - x - d and
    reverse u(y) = 0.9 (y + d) - y.
    """
    itk = pytest.importorskip("itk")
    wrapper = pytest.importorskip("icon_registration.itk_wrapper")
    unigradicon = pytest.importorskip("unigradicon")

    def scale(factor):
        transform = itk.ScaleTransform[itk.D, 3].New()
        transform.SetScale([factor] * 3)
        return transform

    monkeypatch.setattr(wrapper, "register_pair", lambda *a, **k: (scale(1.1), scale(0.9)))
    monkeypatch.setattr(unigradicon, "preprocess", lambda image, modality: image)
    d = np.array([1.5, -1.0, 0.7])
    image = np.zeros((6, 7, 8))
    forward, reverse = ub.register_member(None, image, image, spacing=(2.0, 2.0, 2.0), offset_xyz=d)
    z, y, x = np.mgrid[0:6, 0:7, 0:8].astype(float) * 2.0
    points = np.stack([x, y, z])
    expected_forward = 0.1 * points - d[:, None, None, None]
    expected_reverse = 0.9 * (points + d[:, None, None, None]) - points
    np.testing.assert_allclose(forward, expected_forward, atol=1e-5)
    np.testing.assert_allclose(reverse, expected_reverse, atol=1e-5)


def test_failed_member_still_writes_a_record(monkeypatch, tmp_path):
    """Fails if a failed member makes the JSON write crash instead of recording the case."""
    sitk = pytest.importorskip("SimpleITK")
    script = _load_script("open_lung_unigradicon_case")
    blob = np.zeros((14, 16, 18), dtype=np.float32)
    blob[5:9, 6:10, 7:11] = 500.0
    image = sitk.GetImageFromArray(blob)
    image.SetSpacing((2.0, 2.0, 2.0))
    geometry = script.RUNNER._geometry(image)
    points = geometry.index_to_physical(np.array([[6.0, 6.0, 5.0]] * 5))
    payload = {
        "fixed": image,
        "moving": image,
        "fixed_points": {"primary": points},
        "moving_points": {"primary": points},
        "prealignment": "identity",
        "files_sha256": {"synthetic": "0"},
    }
    monkeypatch.setattr(script.RUNNER, "load_popi", lambda case, workdir: payload)

    def boom(net, fixed_hu, moving_hu, *, spacing, offset_xyz):
        raise RuntimeError("boom")

    monkeypatch.setattr(script.ub, "register_member", boom)
    monkeypatch.setattr(script.ub, "load_network", lambda weights: None)
    out = tmp_path / "out"
    assert (
        script.main(
            [
                "--cohort",
                "popi",
                "--case",
                "bl",
                "--weights",
                str(tmp_path / "w"),
                "--out",
                str(out),
                "--workdir",
                str(tmp_path / "work"),
            ]
        )
        == 0
    )
    record = json.loads((out / "popi_bl.json").read_text())
    assert record["status"] == "target_incomplete"
    assert record["forward"]["member_mean_displacement_mm"] == [None] * 9


def test_forest_is_fit_on_training_rows_only(monkeypatch, tmp_path):
    """Fails if any evaluation landmark reaches the model's fit call."""
    pytest.importorskip("sklearn")
    from sklearn.ensemble import RandomForestRegressor

    learned = _load_script("open_lung_learned_predictor")
    _synthetic_records(tmp_path / "r", np.random.default_rng(6), "jacobian")
    seen = {}
    original = RandomForestRegressor.fit

    def spy(self, x, y, *args, **kwargs):
        seen["rows"] = len(x)
        return original(self, x, y, *args, **kwargs)

    monkeypatch.setattr(RandomForestRegressor, "fit", spy)
    result = learned.evaluate(tmp_path / "r")
    assert seen["rows"] == result["training_landmarks"] == 15 * 120


def test_learned_result_document_matches_saved_files():
    """Fails if a table in the learned-methods result document drifts from its files."""
    ugi = ROOT / "results" / "open_lung_unigradicon"
    learned = ROOT / "results" / "open_lung_learned"
    if not (ugi / "summary.json").exists() or not (learned / "elastix.json").exists():
        pytest.skip("no published learned-methods results on this commit")
    doc = str(ROOT / "docs" / "open_lung_learned_result.md")
    report = _load_script("open_lung_report")
    argv = [
        str(ugi / "summary.json"),
        "--doc",
        doc,
        "--backbone",
        "uniGradICON",
        "--compare",
        str(ugi / "compare_baseline.json"),
        "--names",
        "baseline",
        "unigradicon",
        "--extra-compare",
        str(ugi / "compare_elastix.json"),
        "elastix",
        "unigradicon",
        "--check",
        "--no-figure",
    ]
    assert report.main(argv) == 0
    table = _load_script("open_lung_learned_table")
    assert table.main([str(learned), "--doc", doc, "--check"]) == 0
