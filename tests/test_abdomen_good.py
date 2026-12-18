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
