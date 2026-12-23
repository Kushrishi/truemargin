from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from truemargin import abdomen_good as ag


def _step2():
    spec = importlib.util.spec_from_file_location(
        "abdomen_good_step2", Path("scripts/abdomen_good_step2.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _record(directory: Path, case: str, error, spread, ice) -> None:
    values = {
        "error_mm": list(error),
        "initial_error_mm": [10.0] * len(error),
        "spread_mm": list(spread),
        "ice_mm": list(ice),
        "displacement_mm": [1.0] * len(error),
    }
    names = ("primary", "sensitivity_one_based", "sensitivity_z_one_based")
    record = {
        "cohort": "liv",
        "case": case,
        "status": "complete",
        "readings": {n: {"values": values} for n in names},
    }
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"liv_{case}.json").write_text(json.dumps(record))


def test_setting_is_the_one_step_1_chose():
    step1 = json.loads(Path("results/abdomen_good/step1.json").read_text())
    going_on = {c for c in ("abd", "liv") if step1[c]["outcome"] != "stop"}
    assert set(ag.STEP2_SETTING) == going_on == {"liv"}
    assert ag.STEP2_SETTING["liv"].name == step1["liv"]["chosen"]


def test_only_test_half_liver_cases():
    step2 = _step2()
    split = json.loads(Path("results/abdomen_good/split.json").read_text())
    cases = step2.test_cases()
    assert len(cases) == 21
    assert not {f"liv:{c}" for c in cases} & set(split["tune"])
    with pytest.raises(SystemExit, match="not a test-half"):
        step2.main(["one", "--root", ".", "--step", "forward", "--case", "case1"])


def test_run_refuses_unmerged_code(tmp_path, monkeypatch):
    step2 = _step2()

    class Fake:
        @staticmethod
        def code_is_merged():
            return False, "commit x is not on origin/main"

    monkeypatch.setattr(step2, "_module", lambda name: Fake)
    with pytest.raises(SystemExit, match="waits for the merge"):
        step2.run(tmp_path, 10.0)
    assert not list(tmp_path.iterdir())


def test_h1_needs_the_two_organ_threshold():
    step2 = _step2()
    cases = [f"case{i}" for i in range(21)]
    # 15 of 21 positive: p = 0.078. 16 of 21: p = 0.027, under 0.05 but not 0.025.
    for positive, passed in ((15, False), (16, False), (17, True)):
        rhos = {c: (0.5 if i < positive else -0.1) for i, c in enumerate(cases)}
        assert step2.h1(rhos, cases)["passed"] is passed


def test_h1_counts_missing_cases_against_the_claim():
    step2 = _step2()
    cases = [f"case{i}" for i in range(21)]
    two = step2.h1({c: 0.5 for c in cases[2:]}, cases)
    assert two["passed"] and two["positive_cases"] == 19 and len(two["not_assessable"]) == 2
    assert not step2.h1({c: 0.5 for c in cases[3:]}, cases)["passed"]
    assert not step2.h1({}, cases)["passed"]
    assert not step2.h1({c: -0.5 for c in cases}, cases)["passed"]


def test_patients_with_two_cases_count_once():
    step2 = _step2()
    groups = [["abd:case12", "liv:case14", "liv:case22"], ["liv:case2"], ["abd:case3"]]
    out = step2.patient_means({"case14": 0.2, "case22": 0.6, "case2": 0.5}, groups)
    assert out == {"case14+case22": pytest.approx(0.4), "case2": 0.5}


def test_analysis_on_made_up_records(tmp_path):
    pytest.importorskip("scipy")
    step2 = _step2()
    rng = np.random.default_rng(0)
    expected = step2.test_cases()
    for case in expected:
        error = rng.gamma(2.0, 1.0, 60)
        good, noise = error + rng.normal(0, 0.5, 60), rng.random(60)
        _record(tmp_path / "new", case, error, np.abs(good), noise)
        _record(tmp_path / "old", case, error, noise, noise)
    _record(tmp_path / "new", "case1", [9.0] * 60, noise, noise)  # tuning half: ignored
    out = step2.analyse(tmp_path / "new", tmp_path / "old", expected)
    assert out["H1_disagreement_ranks_error"]["passed"]
    assert out["H1_disagreement_ranks_error"]["cases"] == 21
    assert out["H2_new_minus_lung_setting"]["holds_up"]
    assert not out["H3_combined_minus_disagreement"]["better"]
    assert out["H3_combined_minus_round_trip"]["better"]
    assert "case1" not in out["per_case"]
    assert out["secondary"]["median_case_mean_error_mm"]["before"] == 10.0
    json.dumps(out, allow_nan=False)


def test_a_failed_reverse_direction_does_not_cost_h1_a_case(tmp_path):
    step2 = _step2()
    rng = np.random.default_rng(1)
    expected = step2.test_cases()
    for case in expected:
        error = rng.gamma(2.0, 1.0, 40)
        _record(tmp_path / "new", case, error, error, error)
        _record(tmp_path / "old", case, error, error, error)
    path = tmp_path / "new" / f"liv_{expected[0]}.json"
    record = json.loads(path.read_text())
    for reading in record["readings"].values():
        reading["values"]["ice_mm"] = None
    path.write_text(json.dumps(record))
    out = step2.analyse(tmp_path / "new", tmp_path / "old", expected)
    assert out["H1_disagreement_ranks_error"]["cases"] == 21
    assert out["H3_combined_minus_disagreement"]["cases"] == 20


def test_analyze_waits_for_every_job(tmp_path):
    with pytest.raises(SystemExit, match="own end"):
        _step2().analyze(tmp_path, tmp_path / "out.json")
    assert not (tmp_path / "out.json").exists()
