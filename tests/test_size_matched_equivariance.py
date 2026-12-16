"""Tests for the size-matched equivariance test (docs/size_matched_equivariance_protocol.md)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from truemargin import elastix_backbone as eb
from truemargin import equivariance as eq
from truemargin import size_matched as sm

ROOT = Path(__file__).resolve().parents[1]
SHAPE = (12, 14, 16)
SPACING = (2.0, 2.0, 2.0)


def _script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_frozen_settings():
    assert sm.ARMS == ("translation50", "offset50")
    assert sm.MEMBERS == 50 == eq.MEMBERS
    assert sm.NESTED == 9 == len(eb.OFFSETS_MM)
    assert sm.SEED == 20261216
    assert sm.OFFSET_RANGE_MM == 2.0 == eb.OFFSET_RANGE_MM
    # The new stream must not reuse the published arms' streams.
    assert sm.OFFSET_STREAM >= len(eq.ARMS)


def test_offset50_nests_the_frozen_nine_and_stays_in_range():
    for k in range(sm.NESTED):
        v = sm.perturbation("offset50", k, SHAPE, SPACING)
        assert np.allclose(v.reshape(3, -1), -eb.OFFSETS_MM[k][:, None])
    drawn = np.array([sm.offset_mm(k) for k in range(sm.NESTED, sm.MEMBERS)])
    assert np.all(np.abs(drawn) <= 2.0)
    assert np.array_equal(drawn, np.array([sm.offset_mm(k) for k in range(sm.NESTED, sm.MEMBERS)]))
    assert len({tuple(d) for d in drawn}) == len(drawn)


def test_translation50_is_the_published_arm():
    for k in (0, 7, 49):
        assert np.array_equal(
            sm.perturbation("translation50", k, SHAPE, SPACING),
            eq.perturbation("translation", k, SHAPE, SPACING),
        )
    with pytest.raises(ValueError):
        sm.perturbation("bspline", 0, SHAPE, SPACING)


@pytest.mark.parametrize("arm", sm.ARMS)
def test_perfect_network_has_no_spread_and_offset9_is_nested(tmp_path, arm):
    a = np.array([1.0, -2.0, 0.5])
    calls = {"k": 0}

    def register(fixed, shifted, spacing):
        # The exact answer for tau(p) = p + v is phi(x) = x + a - v.
        v = sm.perturbation(arm, calls["k"], fixed.shape, spacing)
        calls["k"] += 1
        return a[:, None, None, None] - v

    result = sm.run_arm(
        register,
        arm,
        np.zeros(SHAPE),
        np.zeros(SHAPE),
        spacing=SPACING,
        crop_diagonal_mm=100.0,
        scratch=tmp_path,
        members=12,
    )
    expected = {arm, "offset9"} if arm == "offset50" else {arm}
    assert set(result["ensembles"]) == expected
    for summary in result["ensembles"].values():
        assert summary["complete"]
        assert np.allclose(summary["u_mean"].reshape(3, -1), a[:, None], atol=1e-5)
        assert np.allclose(summary["sigma"], 0.0, atol=1e-5)


def test_offset9_complete_even_if_a_later_member_fails(tmp_path):
    calls = {"n": 0}

    def flaky(fixed, shifted, spacing):
        calls["n"] += 1
        if calls["n"] == 11:
            raise RuntimeError("boom")
        return np.zeros((3, *fixed.shape))

    result = sm.run_arm(
        flaky,
        "offset50",
        np.zeros(SHAPE),
        np.zeros(SHAPE),
        spacing=SPACING,
        crop_diagonal_mm=100.0,
        scratch=tmp_path,
        members=12,
    )
    assert result["ensembles"]["offset9"]["complete"]
    assert not result["ensembles"]["offset50"]["complete"]
    assert result["member_reasons"][10].startswith("registration_exception:RuntimeError")


def test_offset_spread_matches_the_nine_member_formula(tmp_path):
    """With a network that ignores the shift, the nine-member spread is the
    spread of the frozen offsets themselves."""

    result = sm.run_arm(
        lambda fixed, shifted, spacing: np.zeros((3, *fixed.shape)),
        "offset50",
        np.zeros(SHAPE),
        np.zeros(SHAPE),
        spacing=SPACING,
        crop_diagonal_mm=100.0,
        scratch=tmp_path,
        members=9,
    )
    d = eb.OFFSETS_MM
    expected = np.sqrt(np.sum(d.var(axis=0)) / 3.0)
    assert np.allclose(result["ensembles"]["offset9"]["sigma"], expected, atol=1e-5)


def test_case_script_rejects_unknown_case():
    module = _script("size_matched_equivariance_case")
    with pytest.raises(SystemExit):
        module.main(
            [
                "--arm",
                "offset50",
                "--cohort",
                "abd",
                "--case",
                "nope",
                "--weights",
                "w",
                "--out",
                "o",
            ]
        )


def _record(cohort: str, case: str, error, spread, readings=("primary",)) -> dict:
    values = {"error_mm": list(error), "spread_mm": list(spread)}
    return {
        "cohort": cohort,
        "case": case,
        "status": "complete",
        "readings": {r: {"values": values} for r in readings},
    }


def test_compare_finds_the_better_ranker(tmp_path):
    module = _script("size_matched_compare")
    rng = np.random.default_rng(1)
    liv_readings = tuple(module.LIVER_READINGS)
    for name in module.ENSEMBLES:
        (tmp_path / name).mkdir()
    for cohort, n in (("abd", 12), ("liv", 12)):
        readings = ("primary",) if cohort == "abd" else liv_readings
        for i in range(n):
            error = rng.gamma(2.0, 1.0, 40)
            good = error + rng.normal(0, 0.3, 40)
            poor = error + rng.normal(0, 3.0, 40)
            for name, spread in (("translation50", good), ("offset50", poor), ("offset9", poor)):
                path = tmp_path / name / f"{cohort}_case{i}.json"
                path.write_text(json.dumps(_record(cohort, f"case{i}", error, spread, readings)))
    result = module.compare(tmp_path)
    assert result["primary_verdict"] == "translation50_ranks_better"
    primary = result["pairs"]["translation50_minus_offset50"]["primary"]
    assert primary["ranking_spread_rho"]["cases"] == 24
    assert primary["accuracy_mean_error"]["verdict"] == "no_established_difference" or (
        primary["accuracy_mean_error"]["median_difference"] == 0.0
    )
    assert set(result["primary_verdict_readings"]) == {
        "primary",
        *[f"pooled_liver_{r}" for r in liv_readings if r != "primary"],
    }
