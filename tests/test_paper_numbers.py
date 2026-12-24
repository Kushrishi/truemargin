"""The preprint's numbers must match the result files they cite."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _numbers():
    spec = importlib.util.spec_from_file_location("paper_numbers", ROOT / "paper" / "numbers.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_paper_numbers_match_result_files() -> None:
    numbers = _numbers()
    assert numbers.OUT.read_text(encoding="utf-8") == numbers.render()


def test_paper_numbers_detect_a_changed_result(tmp_path: Path, monkeypatch) -> None:
    numbers = _numbers()
    for file in {f for _, f, _, _ in numbers.SPEC}:
        target = tmp_path / file
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text((ROOT / file).read_text(encoding="utf-8"), encoding="utf-8")
    summary = tmp_path / "results/open_lung_elastix/summary.json"
    data = json.loads(summary.read_text(encoding="utf-8"))
    data["cohorts"]["ldq"]["primary"]["summary"]["spread_median_rho"] = 0.55
    summary.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(numbers, "ROOT", tmp_path)
    assert "\\newcommand{\\ElxLdqRho}{0.55}" in numbers.render()
    assert numbers.render() != numbers.OUT.read_text(encoding="utf-8")


def test_paper_number_formats() -> None:
    numbers = _numbers()
    assert numbers.fmt(-0.0203, ".2f") == "$-$0.02"
    assert numbers.fmt(1.9e-9, "p") == "$<0.0001$"
    assert numbers.fmt(0.9789, "%") == "97.9\\%"
    assert numbers.fmt(36941, "int") == "36{,}941"
    assert numbers.fmt(["a", "b"], "len") == "2"
    assert numbers.fmt(0.318, "%0") == "32\\%"


def test_macro_names_are_letters_only() -> None:
    """A digit in a TeX macro name ends the name and prints the rest as text."""
    numbers = _numbers()
    assert all(name.isalpha() for name, _, _, _ in numbers.SPEC)


def _sensitivity():
    path = ROOT / "paper" / "miua2027" / "sensitivity.py"
    spec = importlib.util.spec_from_file_location("paper_sensitivity", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_sensitivity_summary_matches_result_files() -> None:
    sens = _sensitivity()
    assert sens.main(["--check"]) == 0


def test_sensitivity_sign_test_counts_ties_and_p() -> None:
    sens = _sensitivity()
    out = sens.sign([0.1, 0.2, -0.1, 0.0])
    assert (out["better"], out["cases"], out["ties"]) == (2, 3, 1)
    assert abs(out["p"] - 1.0) < 1e-12
    budget = sens.caught(
        __import__("numpy").array([5.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
        __import__("numpy").array([4.0, 4.0, 0, 0, 0, 0, 0, 0, 0, 0]),
        3.0,
    )
    assert budget == 0.5
