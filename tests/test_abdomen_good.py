from __future__ import annotations

import pytest

from truemargin import abdomen_good as ag

CASES = {"abd": [f"case{i}" for i in range(1, 31)], "liv": [f"case{i}" for i in range(1, 41)]}


def test_eight_settings_with_unique_names_and_the_lung_setting_among_them():
    names = [s.name for s in ag.SETTINGS]
    assert len(names) == 8 == len(set(names))
    assert ag.LUNG_SETTING in ag.SETTINGS
    assert min(ag.SETTINGS, key=lambda s: s.cost).name == "par0049"


def test_matched_patients_land_in_the_same_half():
    matches = [
        ("liv:case4", "abd:case1"),
        ("liv:case22", "abd:case12"),
        ("liv:case14", "abd:case12"),
    ]
    groups = ag.patient_groups(CASES, matches)
    assert ("abd:case12", "liv:case14", "liv:case22") in groups
    assert sum(len(g) for g in groups) == 70
    halves = ag.split(groups)
    assert sorted(halves["tune"] + halves["test"], key=ag._order) == sorted(
        (f"{c}:{n}" for c, ns in CASES.items() for n in ns), key=ag._order
    )
    for group in groups:
        assert len({("tune" if g in halves["tune"] else "test") for g in group}) == 1
    assert abs(len(halves["tune"]) - len(halves["test"])) <= 4
    assert ag.split(groups) == halves  # frozen seed


def test_unknown_match_is_refused():
    with pytest.raises(ValueError, match="unknown case"):
        ag.patient_groups(CASES, [("liv:case99", "abd:case1")])


def _errors(**medians):
    base = {s.name: [10.0] * 10 for s in ag.SETTINGS}
    base.update({k.replace("_", "+"): v for k, v in medians.items()})
    return base


def test_selection_takes_the_cheaper_setting_within_the_tie():
    e = _errors(par0011_affine_mask=[2.95] * 10, par0049_mask=[3.0] * 10)
    assert ag.select(e)["chosen"] == "par0049+mask"


def test_selection_drops_settings_that_fail_too_often():
    e = _errors(par0011_affine_mask=[1.0] * 8 + [None] * 2, par0011=[4.0] * 10)
    out = ag.select(e)
    assert "par0011+affine+mask" in out["excluded"] and out["chosen"] == "par0011"


def test_step1_outcomes():
    assert ag.step1_outcome(2.9, 11.9) == "good"
    assert ag.step1_outcome(8.0, 11.9) == "better"
    assert ag.step1_outcome(9.0, 11.9) == "stop"
    assert ag.step1_outcome(None, 11.9) == "stop"


def test_header_links_join_identical_fixed_headers_only():
    key = ((512, 512, 90), (0.8, 0.8, 2.5), (0.0, 0.0, 0.0))
    other = ((512, 512, 91), (0.8, 0.8, 2.5), (0.0, 0.0, 0.0))
    links = ag.header_links({"abd:case12": key, "liv:case22": key, "liv:case3": other})
    assert links == [("liv:case22", "abd:case12")]
    assert len(ag.table_links()) == 25


def test_committed_split_matches_the_rule():
    import json
    from pathlib import Path

    split = json.loads(Path("results/abdomen_good/split.json").read_text())
    groups = [tuple(g) for g in split["groups"]]
    assert ag.split(groups) == {"tune": split["tune"], "test": split["test"]}
    assert not set(split["tune"]) & set(split["test"])


def _study():
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location(
        "abdomen_good_study", Path("scripts/abdomen_good_study.py")
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_tune_scores_mean_landmark_error_through_the_frozen_frame(tmp_path, monkeypatch):
    import json

    import numpy as np

    from truemargin import open_lung

    study = _study()
    grid = open_lung.Geometry(
        (20, 20, 20), (2.0, 2.0, 2.0), (0.0, 0.0, 0.0), (1, 0, 0, 0, 1, 0, 0, 0, 1)
    )
    fixed_pts = np.array(
        [[10.0, 10.0, 10.0], [20.0, 12.0, 8.0], [60.0, 10.0, 10.0]]
    )  # last outside
    shift = np.array([1.0, 0.0, 0.0])
    moving_pts = fixed_pts + shift + np.array([3.0, 4.0, 0.0])  # 5 mm off a zero field
    prepared = {
        "grid": grid,
        "translation": shift,
        "spacing": grid.spacing_xyz,
        "fixed_zyx": np.zeros((20, 20, 20)),
        "moving_zyx": np.zeros((20, 20, 20)),
        "loaded": {
            "fixed_points": {"primary": fixed_pts},
            "moving_points": {"primary": moving_pts},
        },
        "record": {"files_sha256": {"a": "b"}},
    }
    monkeypatch.setattr(study.RUNNER, "prepare_case", lambda *a: prepared)
    monkeypatch.setattr(study, "_stages", lambda *a: [])
    monkeypatch.setattr(study.eb, "register_member", lambda *a, **k: np.zeros((3, 20, 20, 20)))
    out = study.tune("par0049", "abd", "case1", tmp_path, tmp_path / "w", tmp_path / "t")
    assert out["failed"] is None and out["landmarks"] == 2 and out["landmarks_outside"] == 1
    assert abs(out["mean_error_mm"] - 5.0) < 1e-9
    saved = json.loads((tmp_path / "t" / "abd_case1_par0049.json").read_text())
    assert saved["mean_error_mm"] == out["mean_error_mm"]


def test_select_reads_tuning_records_per_organ(tmp_path):
    import json

    study = _study()
    split = {"tune": ["abd:case1", "abd:case2", "liv:case1", "liv:case2"], "test": []}
    (tmp_path / "split.json").write_text(json.dumps(split))
    tune = tmp_path / "tune"
    tune.mkdir()
    for s in ag.SETTINGS:
        for c in split["tune"]:
            cohort, case = c.split(":")
            err = 2.0 if s.name == "par0011+affine+mask" else 12.0
            r = {
                "setting": s.name,
                "cohort": cohort,
                "case": case,
                "failed": None,
                "mean_error_mm": err,
            }
            (tune / f"{cohort}_{case}_{s.name.replace('+', '-')}.json").write_text(json.dumps(r))
    out = study.select(tune, tmp_path / "split.json", tmp_path / "step1.json")
    assert out["abd"]["chosen"] == "par0011+affine+mask" and out["abd"]["outcome"] == "good"
    assert out["liv"]["lung_setting_median_mm"] == 12.0


def test_mask_goes_to_the_grid_and_grows_by_ten_mm():
    import numpy as np
    import pytest

    sitk = pytest.importorskip("SimpleITK")
    from truemargin import open_lung

    study = _study()
    source = np.zeros((40, 40, 40), dtype=bool)
    source[20, 20, 20] = True  # one 1 mm voxel at (20, 20, 20) mm
    like = sitk.Image(40, 40, 40, sitk.sitkFloat32)
    grid = open_lung.Geometry(
        (20, 20, 20), (2.0, 2.0, 2.0), (0.0, 0.0, 0.0), (1, 0, 0, 0, 1, 0, 0, 0, 1)
    )
    grown = study._to_grid(source, like, grid, np.zeros(3))
    assert grown[10, 10, 10] and grown[10, 10, 15] and not grown[10, 10, 16]
