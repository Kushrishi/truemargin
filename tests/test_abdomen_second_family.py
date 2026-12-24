from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from truemargin import abdomen_convexadam as ac
from truemargin import abdomen_good as ag

LUNG = json.loads(Path("results/abdomen_good/step1.json").read_text())["abd"][
    "lung_setting_median_mm"
]


def _runner():
    spec = importlib.util.spec_from_file_location(
        "abdomen_second_family", Path("scripts/abdomen_second_family.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _constant(shift_xyz):
    """Stand-in for ConvexAdam: a constant field in voxels, last axis z/y/x."""

    def method(fixed, moving, **options):
        assert all(n % 6 == 0 for n in fixed.shape) and fixed.shape == moving.shape
        return np.broadcast_to(np.array(shift_xyz[::-1], float), (*fixed.shape, 3)).copy()

    return method


def _errors(changed):
    base = {s.name: [20.0] * 15 for s in ac.SETTINGS}
    return {**base, **{f"convexadam-{name}": values for name, values in changed.items()}}


def test_field_is_x_y_z_millimetres_on_the_original_grid():
    image = np.zeros((7, 8, 9))
    field = ac.register(_constant((1, 2, 3)), image, image, (2.0, 3.0, 4.0), ac.SETTINGS[0])
    assert field.shape == (3, 7, 8, 9)
    assert np.allclose(field[:, 0, 0, 0], (2.0, 6.0, 12.0))


def test_padding_keeps_the_origin_and_repeats_the_edge():
    image = np.arange(7.0 * 6 * 5).reshape(7, 6, 5)
    padded = ac.pad_to_multiple(image)
    assert padded.shape == (12, 6, 6)
    assert np.array_equal(padded[:7, :6, :5], image)
    assert np.array_equal(padded[11, :, :5], image[6])


def test_non_finite_field_and_missing_masks_are_errors():
    image = np.zeros((6, 6, 6))
    with pytest.raises(ValueError, match="non-finite"):
        ac.register(_constant((np.nan, 0, 0)), image, image, (2.0,) * 3, ac.SETTINGS[0])
    with pytest.raises(ValueError, match="masks"):
        ac.register(_constant((0, 0, 0)), image, image, (2.0,) * 3, ac.SETTINGS[1])


def test_pass_rule_is_the_one_step_1_used():
    good = ac.select(_errors({"hw4": [ag.GOOD_BAR_MM] * 15}), LUNG)
    assert good["chosen"] == "convexadam-hw4" and good["outcome"] == "good"
    bar = (1 - ag.MIN_GAIN) * LUNG
    assert ac.select(_errors({"hw6": [bar] * 15}), LUNG)["outcome"] == "better"
    assert ac.select(_errors({"hw6": [bar + 0.01] * 15}), LUNG)["outcome"] == "stop"


def test_ties_go_to_the_cheaper_setting_and_failures_exclude():
    tie = ac.select(_errors({"hw4+mask": [3.05] * 15, "hw6": [3.0] * 15}), LUNG)
    assert tie["chosen"] == "convexadam-hw4+mask"
    failed = ac.select(_errors({"hw4": [None, None, *[1.0] * 13]}), LUNG)
    assert failed["excluded"] == ["convexadam-hw4"] and failed["outcome"] == "stop"
    nothing = ac.select({s.name: [None] * 15 for s in ac.SETTINGS}, LUNG)
    assert nothing["chosen"] is None and nothing["outcome"] == "stop"


def test_only_abdomen_tuning_cases(tmp_path):
    runner = _runner()
    split = json.loads(Path("results/abdomen_good/split.json").read_text())
    cases = runner.tuning_cases()
    assert len(cases) == 15 and not {f"abd:{c}" for c in cases} & set(split["test"])
    assert len(runner.jobs()) == 68 and set(ac.REPEAT_CASES) <= set(cases)
    held_out = next(c for c in split["test"] if c.startswith("abd:")).split(":")[1]
    with pytest.raises(SystemExit, match="not an abdomen tuning case"):
        runner.one(tmp_path, tmp_path, held_out, ac.SETTINGS[0], 0)


def test_run_and_select_refuse_to_start_early(tmp_path, monkeypatch):
    runner = _runner()
    monkeypatch.setattr(runner, "_require_merged", lambda: "abc")
    with pytest.raises(SystemExit, match="synthetic check"):
        runner.run(tmp_path, tmp_path)
    with pytest.raises(SystemExit, match="68 registrations have not ended"):
        runner.select(tmp_path, tmp_path, tmp_path / "out.json")


def test_a_job_that_dies_twice_is_recorded_as_a_failure(tmp_path, monkeypatch):
    runner = _runner()
    monkeypatch.setattr(runner, "_require_merged", lambda: "abc")
    monkeypatch.setattr(runner, "_method", lambda: None)
    monkeypatch.setattr(runner, "jobs", lambda: [("case1", ac.SETTINGS[0], 0)])
    local = type("Local", (), {"_check_zips": staticmethod(lambda root: None)})
    monkeypatch.setattr(runner, "_module", lambda name: local)
    calls = []

    def dies(command, **_):
        calls.append(command)
        return type("Done", (), {"returncode": -11})

    monkeypatch.setattr(runner.subprocess, "run", dies)
    (tmp_path / "synthetic.json").write_text('{"passed": true}')
    assert runner.run(tmp_path, tmp_path) == 1
    record = json.loads((tmp_path / "fields/case1_convexadam-hw4_0.json").read_text())
    assert record["failed"] == "ended_twice_without_record:exit_-11" and len(calls) == 2


def test_synthetic_pair_has_the_stated_shift():
    runner = _runner()
    shift = (9, -5, 3)
    fixed, moving = runner.synthetic_pair(shift)
    assert fixed[20, 30, 40] == moving[20 + 3, 30 - 5, 40 + 9]


def test_synthetic_check_catches_a_swapped_axis_or_sign():
    runner = _runner()
    image = np.zeros((97, 110, 125))
    for wrong, expected in (((9, -5, 3), 0.0), ((3, -5, 9), 1.0), ((-9, 5, -3), 1.0)):
        field = ac.register(_constant(wrong), image, image, runner.SPACING, ac.SETTINGS[0])
        error = runner.synthetic_error(field, (9, -5, 3))
        assert error == 0.0 if expected == 0.0 else error > runner.SYNTHETIC_MAX_MM


def test_convexadam_recovers_known_shifts(tmp_path):
    """Runs only where the pinned package and a graphics card are present."""
    pytest.importorskip("convexAdam")
    torch = pytest.importorskip("torch")
    if not torch.cuda.is_available():
        pytest.skip("no graphics card")
    assert _runner().synthetic(tmp_path)["passed"]
