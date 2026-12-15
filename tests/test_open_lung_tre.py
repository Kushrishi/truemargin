"""The Learn2Reg-style TRE summary matches the case records and Learn2Reg's aggregation."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("tre", ROOT / "scripts" / "open_lung_tre_summary.py")
tre = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tre)


def test_aggregation_matches_learn2reg_definition():
    # Learn2Reg: mean, numpy population SD and numpy 0.7 quantile of case means.
    out = tre.learn2reg_aggregate([1.0, 2.0, 3.0, 4.0, 10.0])
    assert out["mean"] == 4.0
    assert np.isclose(out["std"], np.std([1, 2, 3, 4, 10]))  # ddof 0, not 1
    assert not np.isclose(out["std"], np.std([1, 2, 3, 4, 10], ddof=1))
    assert np.isclose(out["tre30"], 3.8)  # linear interpolation between 3 and 4 at 0.7


def test_saved_summary_is_current():
    assert tre.main(["--check"]) == 0


def test_check_fails_on_a_changed_number(tmp_path, monkeypatch):
    saved = json.loads(Path(tre.OUT).read_text())
    saved["cohorts"]["ldq"]["backbones"]["elastix"]["tre"]["mean"] += 0.01
    fake = tmp_path / "summary.json"
    fake.write_text(json.dumps(saved, indent=2, sort_keys=True) + "\n")
    monkeypatch.setattr(tre, "OUT", str(fake))
    assert tre.main(["--check"]) == 1


def test_failed_cases_are_listed_not_filled():
    saved = json.loads(Path(tre.OUT).read_text())
    elx = saved["cohorts"]["ldq"]["backbones"]["elastix"]
    assert "case28" in elx["left_out"]
    assert "case28" not in elx["per_case"]
    assert elx["cases"] == len(elx["per_case"])
