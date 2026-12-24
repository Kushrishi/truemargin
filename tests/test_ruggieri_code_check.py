"""Checks for the Ruggieri code check (their code is not run here)."""

from __future__ import annotations

import ast
import copy
import importlib.util
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def _module(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


check = _module("ruggieri_code_check")


def _case(map_gap=0.0, lm_gap=0.0, rho=1.0, masks=True, drift=0.0):
    return {
        "fixed_body_masks_identical": masks,
        "moving_body_masks_identical": True,
        "map": {"max_abs_difference_in_body": map_gap},
        "readings": {
            "primary": {
                "max_abs_difference": lm_gap,
                "spearman_ours_theirs": rho,
                "ours_vs_original_run_max_gap": drift,
            }
        },
    }


def test_case_grades() -> None:
    assert check.case_grade(_case(0.001, 0.001)) == "matches"
    assert check.case_grade(_case(0.002, 0.0005)) == "small_differences"
    assert check.case_grade(_case(0.0, 0.0, masks=False)) == "small_differences"
    assert check.case_grade(_case(0.5, 0.01, rho=0.995)) == "small_differences"
    assert check.case_grade(_case(0.5, 0.011)) == "material"
    assert check.case_grade(_case(0.5, 0.005, rho=0.98)) == "material"
    assert check.case_grade(_case(drift=0.002)) == "small_differences"
    assert check.case_grade(_case(drift=0.02)) == "material"
    assert check.case_grade(_case(drift=None)) == "material"
    assert check.case_grade({"their_error": "ValueError: x"}) == "their_error"


def test_metrics() -> None:
    body = np.zeros((2, 3, 4), bool)
    body[0] = True
    a = np.zeros(body.shape)
    b = a.copy()
    b[0, 0, 0] = 0.2
    b[1, 0, 0] = 0.7
    m = check.map_metrics(a, b, body)
    assert m["max_abs_difference_in_body"] == 0.2
    assert m["max_abs_difference_outside_body"] == 0.7
    lm = check.landmark_metrics(np.array([0.1, 0.2, 0.3]), np.array([0.1, 0.25, 0.3]))
    assert abs(lm["max_abs_difference"] - 0.05) < 1e-12 and lm["spearman_ours_theirs"] == 1.0


def test_case_selection_is_the_original_run() -> None:
    cases = check.original_cases()
    assert len(cases) == 98
    assert {c for c, _ in cases} == {"ldq", "popi", "abd", "liv"}


def test_calibration_check_matches_itself() -> None:
    """Their side reproduced with our functions must give an exact match."""
    h2h = check._h2h()
    rs = check.rs
    theirs = {}
    for key, block in check._blocks().items():
        if not key.startswith("popi/"):
            continue
        cases = block["cases"]
        n = len(cases)
        folds = [sorted(int(i) for i in t) for t in rs.kfold_splits(n)]
        tre = np.concatenate([c["tre"] for c in cases])
        arms = {}
        for arm in h2h.ARMS:
            scalars = []
            for test in folds:
                train = [i for i in range(n) if i not in set(test)]
                scalars.append(
                    rs.fit_c_grid(
                        np.concatenate([cases[i]["tre"] for i in train]),
                        np.concatenate([cases[i][arm] for i in train]),
                    )
                )
            oof = h2h._oof(cases, arm)
            lece = rs.compute_lece(tre, np.concatenate(oof))
            fold_lece = [
                rs.compute_lece(
                    np.concatenate([cases[i]["tre"] for i in t]),
                    np.concatenate([oof[i] for i in t]),
                )
                for t in folds
            ]
            arms[arm] = {
                "fold_scalars": scalars,
                "lece_pooled_out_of_fold_mm": lece,
                "kfold_calibrate_scalars": list(scalars),
                "kfold_calibrate_test_lece_mm": fold_lece,
                "kfold_calibrate_test_cases": folds,
            }
        theirs[key] = {"folds": folds, "arms": arms}
    out = check.calibration_check(theirs, only="popi/")
    assert out["blocks"]
    assert out["matches"] is True
    key = next(iter(theirs))
    theirs[key]["arms"]["spread"]["kfold_calibrate_test_lece_mm"][0] += 1e-3
    assert check.calibration_check(theirs, only="popi/")["matches"] is False


def test_their_side_imports_nothing_of_ours() -> None:
    tree = ast.parse((ROOT / "scripts" / "ruggieri_code_check_theirs.py").read_text())
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module.split(".")[0])
    assert "truemargin" not in names
    assert names <= {
        "__future__",
        "argparse",
        "json",
        "os",
        "sys",
        "types",
        "pathlib",
        "numpy",
        "torch",
        "conventions_check",
        "runner",
        "sklearn",
        "validation",
    }


def test_their_commit_is_pinned_everywhere() -> None:
    commit = "796f2f6d8012ea13ab0aedb4f8ad7d4e8cea3a21"
    assert commit in (ROOT / ".github" / "ruggieri_their_env.sh").read_text()
    assert commit in (ROOT / ".github" / "workflows" / "ruggieri-code-check.yml").read_text()
    assert commit in (ROOT / "docs" / "ruggieri_code_check_protocol.md").read_text()


def test_amended_grade_ignores_stored_gap_only() -> None:
    assert check.case_grade(_case(drift=0.02), amended=True) == "matches"
    assert check.case_grade(_case(drift=None), amended=True) == "matches"
    assert check.case_grade(_case(0.5, 0.011, drift=0.0), amended=True) == "material"
    assert check.case_grade(_case(0.002, 0.0005), amended=True) == "small_differences"


def _stored(cohort: str, case: str) -> dict:
    return json.loads((check.RECORDS[cohort] / f"{cohort}_{case}.json").read_text())


def test_reproduction_label(tmp_path: Path) -> None:
    record = _stored("ldq", "case1")
    (tmp_path / "ldq_case1.json").write_text(json.dumps(record))
    same = check.reproduction("ldq", "case1", None, tmp_path)
    assert same["full_record"] and not same["material"]
    assert same["max_member_mean_displacement_gap_mm"] == 0.0
    assert same["readings"]["primary"]["error_mm"]["max_abs_gap"] == 0.0
    shifted = copy.deepcopy(record)
    shifted["forward"]["member_mean_displacement_mm"][3] += 0.06
    (tmp_path / "ldq_case1.json").write_text(json.dumps(shifted))
    assert check.reproduction("ldq", "case1", None, tmp_path)["material"]
    missing = check.reproduction("ldq", "case2", None, tmp_path)
    assert not missing["regenerated_record"] and missing["material"]


def test_amended_compare_equals_original_on_identical_inputs(tmp_path: Path) -> None:
    """If regeneration and our map reproduce exactly, the amended compare must equal the
    original compare on the same cases; a case without a full record is left out."""
    cases = [k for k in check.original_cases() if k[0] == "ldq"][:7]
    regen = tmp_path / "regen"
    regen.mkdir()
    found = {}
    for cohort, case in cases:
        record = _stored(cohort, case)
        if case == cases[-1][1]:
            record["reverse"]["complete"] = False
        (regen / f"{cohort}_{case}.json").write_text(json.dumps(record))
        sig = json.loads((check.ORIGINAL / "sigma_h" / f"{cohort}_{case}.json").read_text())
        found[(cohort, case)] = {
            "ours_at_landmarks": sig["sigma_h"],
            "theirs_at_landmarks": sig["sigma_h"],
        }
    out = tmp_path / "out"
    out.mkdir()
    s = check.amended_compares(found, regen, True, out)
    assert s["cases_in_regenerated_compares"] == 6
    assert s["left_out"] == [f"{cases[-1][0]}_{cases[-1][1]}"]
    block = json.loads((out / "head_to_head_amendment_1_ldq.json").read_text())
    assert block["regenerated_ours"] == block["original_same_cases"]
    assert block["regenerated_theirs"] == block["original_same_cases"]
    assert block["original_same_cases"]["readings"]


def test_regeneration_uses_the_original_commits() -> None:
    wf = (ROOT / ".github" / "workflows" / "ruggieri-fields-regenerate.yml").read_text()
    doc = (ROOT / "docs" / "ruggieri_code_check_amendment_1.md").read_text()
    for commit in (
        "59acefb89cb48a186249f83d2c2f5c990775c66c",
        "f59324d989f360c143758877cfefd109cb9cda1a",
    ):
        assert commit in wf
        assert commit[:7] in doc
    assert "retention-days: 7" not in wf
    check_wf = (ROOT / ".github" / "workflows" / "ruggieri-code-check.yml").read_text()
    assert "49253592803" not in check_wf and "fields_run" in check_wf
