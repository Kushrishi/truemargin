"""Checks for the single-pair round-trip comparison (no registration is run)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_verdict_rule() -> None:
    compare = _module("round_trip_pair_compare")
    assert compare.verdict(0.01, 0.2) == "non_inferior_and_better"
    assert compare.verdict(-0.09, 0.05) == "non_inferior"
    assert compare.verdict(-0.3, -0.11) == "worse"
    assert compare.verdict(-0.15, 0.02) == "inconclusive"


def test_compare_runs_on_stand_in_records(tmp_path: Path) -> None:
    """Ensemble records stand in for pair records: H3 must then be exactly zero."""
    compare = _module("round_trip_pair_compare")
    for path in sorted((ROOT / "results/open_lung_elastix/cases").glob("ldq_case*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("status") == "complete":
            (tmp_path / path.name).write_text(json.dumps(record), encoding="utf-8")
    result = compare.compare(tmp_path)
    assert result["assessable_cases"] == result["frozen_cases"] == 29
    assert result["H3_pair_mean_minus_ice_mean"]["median_difference"] == 0.0
    assert result["status"] == "complete"


def test_compare_counts_unreproduced_cases(tmp_path: Path) -> None:
    compare = _module("round_trip_pair_compare")
    paths = sorted((ROOT / "results/open_lung_elastix/cases").glob("ldq_case*.json"))
    kept = 0
    for path in paths:
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("status") != "complete":
            continue
        if kept < 4:
            record["status"] = "not_reproduced"
        kept += 1
        (tmp_path / path.name).write_text(json.dumps(record), encoding="utf-8")
    result = compare.compare(tmp_path)
    assert result["status"] == "no_verdict_not_reproduced"
    assert result["H1_pair_own_minus_spread"]["verdict"] == "no_verdict"


def test_reproduction_check_flags_a_changed_member() -> None:
    pytest.importorskip("SimpleITK")
    case = _module("round_trip_pair_case")
    old = json.loads(
        (ROOT / "results/open_lung_elastix/cases/ldq_case1.json").read_text(encoding="utf-8")
    )
    values = old["readings"]["primary"]["values"]
    good = {d: float(old[d]["member_mean_displacement_mm"][0]) for d in ("forward", "reverse")}
    assert case.check_reproduction(old, good, values)["ok"]
    bad = dict(good, reverse=good["reverse"] + 0.2)
    assert not case.check_reproduction(old, bad, values)["ok"]
