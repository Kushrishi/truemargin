import importlib.util
from pathlib import Path

import numpy as np
import pytest

spec = importlib.util.spec_from_file_location(
    "radius_width_compare",
    Path(__file__).resolve().parents[1] / "scripts/radius_width_compare.py",
)
rw = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rw)


def synthetic(n_cases=12, n=200, seed=0):
    rng = np.random.default_rng(seed)
    cases = []
    for i in range(n_cases):
        s = rng.uniform(0.5, 3.0, n)
        err = np.abs(rng.normal(0, s))
        cases.append(
            {
                "case": f"c{i}",
                "error": err,
                "spread": s,
                "ice": s * 2,
                "sigma_h": rng.uniform(0.1, 1, n),
                "constant": np.ones(n),
            }
        )
    return cases


def test_matched_scale_reaches_coverage():
    cases = synthetic()
    for arm in rw.ARMS:
        m = rw.matched(cases)
        assert m["coverage"][arm] >= 0.9 - 1e-9
        assert m["coverage"][arm] < 0.92


def test_scale_invariant_signal_gives_same_width():
    cases = synthetic()
    m = rw.matched(cases)
    np.testing.assert_allclose(m["widths"]["ice"], m["widths"]["spread"], rtol=1e-9)


def test_informative_signal_is_narrower_than_constant():
    cases = synthetic()
    m = rw.matched(cases)
    assert np.median(rw.log_ratio(m["widths"], "spread", "constant")) < 0


def test_refuses_abdomen():
    with pytest.raises(SystemExit):
        rw.load_cases("abd")


def test_deployable_runs():
    out = rw.deployable(synthetic(n_cases=10, n=50))
    assert set(out) == set(rw.ARMS)
    assert 0.8 < out["spread"]["mean_case_coverage"] <= 1.0
