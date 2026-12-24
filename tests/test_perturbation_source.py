"""Checks for the seed-only and offset-only comparison (no registration is run)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
SAVED = ROOT / "results" / "open_lung_elastix" / "cases"


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


compare = _module("perturbation_source_compare")


def test_verdict_rule() -> None:
    assert compare.verdict(0.01, 0.2) == "ranks_better"
    assert compare.verdict(-0.09, 0.05) == "ranks_about_as_well"
    assert compare.verdict(-0.3, -0.11) == "ranks_worse"
    assert compare.verdict(-0.15, 0.02) == "not_established"
    assert compare.verdict(-0.10, 0.02) == "not_established"


def test_overall_wording() -> None:
    good, worse, unclear = "ranks_about_as_well", "ranks_worse", "not_established"
    assert compare.overall(good, "ranks_better") == "neither_alone_shown_worse"
    assert compare.overall(good, worse) == "mainly_seed"
    assert compare.overall(worse, "ranks_better") == "mainly_offset"
    assert compare.overall(good, unclear) == "seed_about_as_well_offset_not_established"
    assert compare.overall(unclear, good) == "offset_about_as_well_seed_not_established"
    assert compare.overall(worse, worse) == "each_alone_ranks_worse"
    assert compare.overall(worse, unclear) == "not_established"


def test_reproduction_summary_uses_tolerance() -> None:
    ok = {"case1": {"max_member_mean_displacement_gap_mm": 0.05}}
    assert compare.reproduction_summary(ok)["reproduced"] is True
    bad = dict(ok, case2={"max_member_mean_displacement_gap_mm": 0.051})
    out = compare.reproduction_summary(bad)
    assert out["reproduced"] is False and out["cases_outside_tolerance"] == ["case2"]


def test_member_plans_change_one_thing() -> None:
    case = _module("perturbation_source_case")
    eb = case.eb
    planned, seed, offset = (case.member_plan(a) for a in case.ARMS)
    assert len(planned) == len(seed) == len(offset) == eb.MEMBERS == 9
    for k in range(eb.MEMBERS):
        np.testing.assert_array_equal(planned[k][0], eb.OFFSETS_MM[k])
        assert planned[k][1] == eb.RANDOM_SEED_BASE + k
        np.testing.assert_array_equal(seed[k][0], np.zeros(3))
        assert seed[k][1] == planned[k][1]
        np.testing.assert_array_equal(offset[k][0], planned[k][0])
        assert offset[k][1] == eb.RANDOM_SEED_BASE
    assert len({s for _, s in seed}) == 9
    assert len({tuple(o) for o, _ in offset}) == 9


def test_run_arm_marks_failed_member_incomplete() -> None:
    case = _module("perturbation_source_case")
    shape = (6, 6, 6)
    prepared = {
        "fixed_zyx": np.zeros(shape),
        "moving_zyx": np.zeros(shape),
        "spacing": (2.0, 2.0, 2.0),
        "diagonal": 100.0,
    }
    calls = []

    def register(fixed, moving, *, spacing, parameter_file, offset_xyz, random_seed):
        calls.append((tuple(offset_xyz), random_seed))
        if random_seed == 1003:
            raise RuntimeError("boom")
        return np.full((3, *shape), 0.1 * (random_seed - 999))

    out = case.run_arm(register, prepared, [], "seed_only")
    assert not out["complete"] and "u_mean" not in out
    assert out["member_reasons"][3].startswith("registration_exception")
    assert all(off == (0.0, 0.0, 0.0) for off, _ in calls)

    def good(fixed, moving, *, spacing, parameter_file, offset_xyz, random_seed):
        return np.full((3, *shape), 0.1 * (random_seed - 999))

    out = case.run_arm(good, prepared, [], "offset_only")
    assert out["complete"] and out["u_mean"].shape == (3, *shape)
    np.testing.assert_allclose(out["sigma"], 0.0, atol=1e-6)  # same seed, same stub field


def _stand_in(tmp_path: Path, shift: dict[str, float]) -> None:
    """Saved ensemble records stand in for each arm; ``shift`` scrambles an arm's spread."""
    rng = np.random.default_rng(0)
    for path in sorted(SAVED.glob("ldq_case*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("status") != "complete":
            continue
        primary = record["readings"]["primary"]["values"]
        for arm in ("planned", "seed_only", "offset_only"):
            spread = [None if v is None else float(v) for v in primary["spread_mm"]]
            if shift.get(arm):
                spread = [None if v is None else float(rng.random()) for v in spread]
            arm_record = {
                "status": "complete",
                "readings": {"primary": {"error_mm": primary["error_mm"], "spread_mm": spread}},
            }
            stem = path.stem
            (tmp_path / f"{stem}_{arm}.json").write_text(json.dumps(arm_record))


def test_identical_arms_rank_about_as_well(tmp_path: Path) -> None:
    _stand_in(tmp_path, {})
    result = compare.compare(tmp_path)
    assert result["cases_analysed"] == 29
    for arm in ("seed_only", "offset_only"):
        assert result["primary"][arm]["median_difference"] == 0.0
        assert result["primary"][arm]["verdict"] == "ranks_about_as_well"
    assert result["overall"] == "neither_alone_shown_worse"
    assert result["primary_and_sensitivity_agree"] is True


def test_random_spread_ranks_worse(tmp_path: Path) -> None:
    _stand_in(tmp_path, {"offset_only": 1.0})
    result = compare.compare(tmp_path)
    assert result["primary"]["offset_only"]["verdict"] == "ranks_worse"
    assert result["primary"]["seed_only"]["verdict"] == "ranks_about_as_well"
    assert result["sensitivity_own_error"]["offset_only"]["verdict"] == "ranks_worse"
    assert result["overall"] == "mainly_seed"


def test_too_many_lost_cases_is_not_established(tmp_path: Path) -> None:
    _stand_in(tmp_path, {})
    for path in sorted(tmp_path.glob("*_seed_only.json"))[:4]:
        path.unlink()
    result = compare.compare(tmp_path)
    assert len(result["cases_lost"]) == 4
    assert result["overall"] == "not_established"


def test_interval_levels_nest() -> None:
    values = np.random.default_rng(1).normal(size=29)
    wide = compare.interval(values, 0.975)
    narrow = compare.interval(values, 0.95)
    assert wide[0] <= narrow[0] <= narrow[1] <= wide[1]


def test_reproduction_report() -> None:
    case = _module("perturbation_source_case")
    old = json.loads((SAVED / "ldq_case1.json").read_text(encoding="utf-8"))
    planned = {"member_mean_displacement_mm": old["forward"]["member_mean_displacement_mm"]}
    values = {"primary": {"spread_mm": old["readings"]["primary"]["values"]["spread_mm"]}}
    out = case.reproduction(old, planned, values)
    assert out["max_member_mean_displacement_gap_mm"] == 0.0
    assert out["max_landmark_spread_gap_mm"] == 0.0
    planned["member_mean_displacement_mm"] = [
        v + 0.2 for v in planned["member_mean_displacement_mm"]
    ]
    assert case.reproduction(old, planned, values)[
        "max_member_mean_displacement_gap_mm"
    ] == pytest.approx(0.2)


def test_score_arm_leaves_shared_record_alone() -> None:
    case = _module("perturbation_source_case")
    seen = {}

    def score_case(prepared, forward, reverse):
        assert forward.complete and not reverse.complete
        prepared["record"]["readings"] = {
            "primary": {"values": {"error_mm": [1.0], "spread_mm": [0.5], "initial_error_mm": [2]}}
        }
        seen["reverse"] = prepared["record"]["reverse"]

    runner = SimpleNamespace(score_case=score_case)
    prepared = {"record": {"case": "case1"}}
    out = case.score_arm(runner, prepared, {"u_mean": np.zeros(1), "sigma": np.zeros(1)})
    assert out["primary"]["spread_mm"] == [0.5]
    assert "readings" not in prepared["record"]
    assert seen["reverse"]["complete"] is False


def test_main_refuses_partial_data_and_overwrite(tmp_path: Path) -> None:
    cases = tmp_path / "cases"
    cases.mkdir()
    _stand_in(cases, {})
    next(cases.glob("*_planned.json")).unlink()
    out = tmp_path / "compare.json"
    with pytest.raises(SystemExit, match="86 of 87"):
        compare.main(["--cases", str(cases), "--out", str(out)])
    assert compare.main(["--cases", str(cases), "--out", str(out), "--final"]) == 0
    assert len(json.loads(out.read_text())["cases_lost"]) == 1
    with pytest.raises(SystemExit, match="never overwritten"):
        compare.main(["--cases", str(cases), "--out", str(out), "--final"])


def test_real_runner_has_the_calls_used() -> None:
    """The case script must call functions that exist on the real runner module."""
    case = _module("perturbation_source_case")
    runner = case._runner()
    assert callable(runner.prepare_case) and callable(runner.score_case)
    source = (ROOT / "scripts" / "perturbation_source_case.py").read_text(encoding="utf-8")
    assert "runner.RUNNER" not in source


def test_ldq_cache_is_read_when_set(tmp_path: Path, monkeypatch) -> None:
    case = _module("perturbation_source_case")
    runner = case._runner()
    (tmp_path / "case1_landmarks1.txt").write_bytes(b"1 2 3\n")
    monkeypatch.setenv("TRUEMARGIN_LDQ_CACHE", str(tmp_path))
    assert runner._ldq_member("case1_landmarks1.txt") == b"1 2 3\n"
