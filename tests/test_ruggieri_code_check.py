"""Checks for the Ruggieri code check (their code is not run here)."""

from __future__ import annotations

import ast
import importlib.util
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
