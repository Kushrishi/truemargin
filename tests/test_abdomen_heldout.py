from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from truemargin import abdomen_convexadam as ac
from truemargin import elastix_backbone as eb
from truemargin import open_abdomen


def _runner():
    spec = importlib.util.spec_from_file_location(
        "abdomen_heldout_test", Path("scripts/abdomen_heldout_test.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _record(directory: Path, case: str, error, spread, ice, status="complete") -> None:
    values = {
        "error_mm": list(error),
        "initial_error_mm": [10.0] * len(error),
        "spread_mm": list(spread),
        "ice_mm": list(ice),
        "displacement_mm": [1.0] * len(error),
    }
    names = open_abdomen.READINGS["abd"]  # what the scoring code writes for abdomen
    record = {"cohort": "abd", "case": case, "status": status}
    if status == "complete":
        record["readings"] = {n: {"values": values} for n in names}
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"abd_{case}.json").write_text(json.dumps(record))


def _made_up(root: Path, runner, sign: float) -> list[str]:
    rng = np.random.default_rng(0)
    expected = runner.heldout_cases()
    for case in expected:
        error = rng.gamma(2.0, 1.0, 60)
        spread = 20 + sign * error + rng.normal(0, 0.5, 60)
        noise = rng.random(60)
        _record(root / "new", case, error, spread, noise)
        _record(root / "old", case, error, noise, noise)
    return expected


def test_setting_is_the_one_the_tuning_cases_chose():
    chosen = json.loads(Path("results/abdomen_good/second_family.json").read_text())
    assert chosen["chosen"] == ac.TEST_SETTING.name and chosen["outcome"] == "better"


def test_only_the_15_held_out_cases(tmp_path):
    runner = _runner()
    tune = json.loads(Path("results/abdomen_good/split.json").read_text())["tune"]
    cases = runner.heldout_cases()
    assert len(cases) == 15 and not {f"abd:{c}" for c in cases} & set(tune)
    root = ["--root", str(tmp_path), "--step1-root", str(tmp_path)]
    with pytest.raises(SystemExit, match="not a held-out"):
        runner.main(["one", *root, "--step", "forward", "--case", "case1"])


def test_nothing_held_out_runs_before_the_merge(tmp_path, monkeypatch):
    runner = _runner()

    def refuse():
        raise SystemExit("merge the plan first")

    monkeypatch.setattr(runner.family, "_require_merged", refuse)
    root = ["--root", str(tmp_path), "--step1-root", str(tmp_path)]
    for action in (["run"], ["one", "--step", "score", "--case", "case2"]):
        with pytest.raises(SystemExit, match="merge the plan"):
            runner.main([*action, *root])
    assert not list(tmp_path.iterdir())


def test_offset_is_taken_out_of_the_field():
    rng = np.random.default_rng(3)
    image = rng.random((24, 24, 24))
    offset = np.array([2.0, -4.0, 6.0])
    shifted = ac.shift_image(image, offset, (2.0, 2.0, 2.0))
    # Voxel shift +1 x, -2 y, +3 z: the content at p moves to p + offset.
    assert shifted[10, 10, 10] == pytest.approx(image[10 - 3, 10 + 2, 10 - 1])

    def finds_the_offset(fixed, moving, **_):
        """A perfect method on identical images: it returns the shift it was given."""
        k = next(calls)
        voxels = eb.OFFSETS_MM[k][::-1] / 2.0
        return np.broadcast_to(voxels, (*fixed.shape, 3)).copy()

    calls = iter(range(9))
    out = ac.run_ensemble(finds_the_offset, image, image, (2.0,) * 3, 100.0, eb.OFFSETS_MM)
    assert out["complete"] and np.abs(out["u_mean"]).max() < 1e-6 and out["sigma"].max() < 1e-6


def test_one_failed_member_makes_the_direction_incomplete():
    image = np.zeros((12, 12, 12))
    calls = iter(range(9))

    def fails_once(fixed, moving, **_):
        if next(calls) == 4:
            raise RuntimeError("no")
        return np.zeros((*fixed.shape, 3))

    out = ac.run_ensemble(fails_once, image, image, (2.0,) * 3, 100.0, eb.OFFSETS_MM)
    assert not out["complete"] and "u_mean" not in out and len(out["member_reasons"]) == 9


def test_pass_fail_and_not_established(tmp_path):
    runner = _runner()
    expected = _made_up(tmp_path / "a", runner, 1.0)
    good = runner.analyse(tmp_path / "a/new", tmp_path / "a/old", expected)
    h1 = good["H1_disagreement_ranks_error"]
    assert h1["verdict"] == "pass" and h1["cases"] == 15
    assert good["registration_label"] == "better, not yet good"
    assert h1["alpha"] == ac.TEST_ALPHA
    json.dumps(good, allow_nan=False)
    _made_up(tmp_path / "b", runner, -1.0)
    bad = runner.analyse(tmp_path / "b/new", tmp_path / "b/old", expected)
    assert bad["H1_disagreement_ranks_error"]["verdict"] == "fail"
    for case in expected[:2]:
        _record(tmp_path / "a/new", case, [], [], [], status="target_incomplete")
    missing = runner.analyse(tmp_path / "a/new", tmp_path / "a/old", expected)
    h1 = missing["H1_disagreement_ranks_error"]
    assert h1["verdict"] == "not established" and not h1["passed"]


def test_blur_arm_is_not_displaced_and_whole_voxel_arm_is_not_blurred():
    image = np.random.default_rng(4).random((20, 20, 20))
    inner = (slice(4, 16),) * 3
    for offset in eb.OFFSETS_MM:
        blurred, moved = ac.member_image(image, offset, (2.0,) * 3, "blur")
        assert not moved.any() and blurred[inner].std() < image[inner].std()
        whole, moved = ac.member_image(image, offset, (2.0,) * 3, "whole_voxel")
        x, y, z = (moved / 2.0).astype(int)
        assert np.allclose(whole[inner], np.roll(image, (z, y, x), (0, 1, 2))[inner])


def test_blur_arm_on_the_held_out_cases_follows_the_control(tmp_path):
    control = json.loads(Path("results/abdomen_good/heldout/blur_control.json").read_text())
    assert control["decision"]["rule"] == "offset-and-resampling ensemble"
    runner = _runner()
    assert "blur" in runner.STEPS
    expected = _made_up(tmp_path, runner, 1.0)
    (tmp_path / "blur").mkdir()
    for i, case in enumerate(expected):
        record = {"complete": i > 0, "error_mm": [1.0, 2, 3, 4], "spread_mm": [1.0, 2, 4, 3]}
        (tmp_path / f"blur/abd_{case}.json").write_text(json.dumps(record))
    out = runner.analyse(tmp_path / "new", tmp_path / "old", expected, tmp_path / "blur")
    blur = out["blur_only_secondary"]
    assert blur["cases"] == 14 and blur["left_out"] == expected[:1]
    assert blur["median_rho"] == pytest.approx(0.8)
    assert blur["planned_minus_blur"]["cases"] == 14
    assert out["H1_disagreement_ranks_error"]["cases"] == 15
    json.dumps(out, allow_nan=False)


def test_blur_rule():
    def rule(offset, blur):
        return ac.blur_decision({"offset": {"a": offset}, "blur": {"a": blur}})["rule"]

    assert rule(0.6, 0.29) == "offset ensemble"
    assert rule(0.6, 0.3) == "offset-and-resampling ensemble"
    assert rule(0.6, 0.6) == rule(-0.1, -0.5) == "stop and ask"


def test_label_follows_the_held_out_error():
    assert ac.heldout_label(6.61, 9.454) == "better, not yet good"
    assert ac.heldout_label(2.0, 9.454) == "better, not yet good"
    assert "not supported" in ac.heldout_label(6.63, 9.454)


def test_thirteen_of_fifteen_positive_is_needed():
    step2 = _runner().step2
    cases = [f"case{i}" for i in range(15)]
    for positive, verdict in ((13, "pass"), (12, "not established"), (7, "fail")):
        rhos = {c: (0.5 if i < positive else -0.1) for i, c in enumerate(cases)}
        assert ac.verdict(step2.h1(rhos, cases)) == verdict
    one_missing = step2.h1({c: 0.5 for c in cases[1:]}, cases)
    assert ac.verdict(one_missing) == "pass"


def test_analyze_waits_for_every_job_and_runs_once(tmp_path):
    runner = _runner()
    with pytest.raises(SystemExit, match="own end"):
        runner.analyze(tmp_path, tmp_path / "out.json")
