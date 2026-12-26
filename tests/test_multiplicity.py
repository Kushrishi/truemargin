"""The post hoc Holm table must be current, and Holm must reject a planted error."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "paper" / "miua2027" / "multiplicity.py"


def _module():
    spec = importlib.util.spec_from_file_location("multiplicity", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_holm_known_values():
    # Textbook example: p = 0.01, 0.04, 0.03, 0.005 -> 0.03, 0.06, 0.06, 0.02.
    adjusted = _module().holm([0.01, 0.04, 0.03, 0.005])
    assert [round(a, 6) for a in adjusted] == [0.03, 0.06, 0.06, 0.02]


def test_holm_is_not_bonferroni():
    # A Bonferroni slip (m * p for every test) would give 0.04 here, not 0.02.
    assert _module().holm([0.01, 0.02])[1] == 0.02


def test_family_matches_table_one():
    assert len(_module().FAMILY) == 21


def test_multiplicity_up_to_date():
    module = _module()
    import json

    expected = json.dumps(module.summary(), indent=2) + "\n"
    assert module.OUT.read_text() == expected


def test_brats_counts_match_frozen_compare():
    import json

    module = _module()
    counts = module.brats_ties()
    compare = json.loads((module.ROOT / "results/bratsreg_equal_cost/compare.json").read_text())
    h1 = compare["readings"]["physical"]["ranking"]["H1"]
    assert counts["wins"] == h1["second_better_cases"]
    assert counts["wins"] + counts["losses"] + counts["ties"] == h1["cases"]
    from scipy.stats import binomtest

    recomputed = binomtest(counts["wins"], counts["untied"]).pvalue
    assert abs(recomputed - h1["sign_test_two_sided_p"]) < 1e-12
