"""Checks for the post-hoc risk-coverage and sparsification analysis."""

import importlib.util
import json
import math
import shutil
from pathlib import Path

import numpy as np
import pytest
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "ranking_metrics", ROOT / "scripts/ranking_metrics.py"
)
metrics = importlib.util.module_from_spec(spec)
spec.loader.exec_module(metrics)

ERRORS = [1.0, 2.0, 3.0]


def test_hand_computed_risk_curves():
    assert metrics.risk_curve(ERRORS, ERRORS) == [1.0, 1.5, 2.0]
    assert metrics.risk_curve(ERRORS, [3.0, 2.0, 1.0]) == [3.0, 2.5, 2.0]
    assert metrics.aurc(ERRORS, ERRORS) == pytest.approx(1.5)
    assert metrics.aurc(ERRORS, [3.0, 2.0, 1.0]) == pytest.approx(2.5)


def test_oracle_random_and_inverted_rankings():
    oracle = metrics.signal_metrics(ERRORS, ERRORS)
    assert oracle["excess_aurc_mm"] == 0
    assert oracle["normalized_aurc"] == 0
    assert oracle["ause"] == 0
    inverted = metrics.signal_metrics(ERRORS, [-x for x in ERRORS])
    assert inverted["normalized_aurc"] == pytest.approx(2.0)
    assert inverted["spearman"] == pytest.approx(-1.0)
    assert metrics.aurc(ERRORS, [5.0, 5.0, 5.0]) == pytest.approx(2.0)
    with pytest.raises(ValueError, match="constant"):
        metrics.spearman(ERRORS, [5.0, 5.0, 5.0])


def test_ties_are_averaged_not_ordered_by_index():
    errors = [3.0, 1.0, 2.0]
    assert metrics.risk_curve(errors, [0.0, 0.0, 1.0]) == pytest.approx([2.0, 2.0, 2.0])
    assert metrics.risk_curve([1.0, 3.0, 2.0], [0.0, 0.0, 1.0]) == pytest.approx([2.0, 2.0, 2.0])


def test_sparsification_matches_definition():
    errors = [1.0, 2.0, 3.0, 4.0]
    scores = [0.1, 0.4, 0.2, 0.3]
    curve = metrics.sparsification_curve(errors, scores)
    assert curve[0] == pytest.approx(1.0)
    assert curve[1] == pytest.approx((1.0 + 3.0 + 4.0) / 3 / 2.5)
    assert metrics.kept_error_ratio(errors, scores, 0.5) == pytest.approx((1.0 + 3.0) / 2 / 2.5)
    result = metrics.signal_metrics(errors, scores)
    assert result["ause"] == pytest.approx(result["excess_aurc_mm"] / 2.5)


def test_against_independent_numpy_and_scipy():
    rng = np.random.default_rng(7)
    for _ in range(20):
        errors = rng.gamma(2.0, 1.0, 50)
        scores = errors * rng.uniform(0.2, 1.8, 50) + rng.normal(0, 0.5, 50)
        order = np.argsort(scores, kind="stable")
        curve = np.cumsum(errors[order]) / np.arange(1, 51)
        oracle = (np.cumsum(np.sort(errors)) / np.arange(1, 51)).mean()
        expected = (curve.mean() - oracle) / (errors.mean() - oracle)
        result = metrics.signal_metrics(errors.tolist(), scores.tolist())
        assert result["normalized_aurc"] == pytest.approx(expected, abs=1e-12)
        assert result["spearman"] == pytest.approx(spearmanr(scores, errors).statistic, abs=1e-12)


@pytest.mark.parametrize(
    "errors, scores",
    [([], []), ([1.0], [1.0, 2.0]), ([math.nan], [1.0]), ([-1.0], [1.0]), ([1.0], [math.inf])],
)
def test_invalid_inputs_are_rejected(errors, scores):
    with pytest.raises(ValueError):
        metrics.risk_curve(errors, scores)


def test_saved_result_reproduces_from_saved_records():
    saved = (ROOT / metrics.DEFAULT_OUTPUT).read_text()
    assert metrics.render(metrics.analyze(ROOT)) == saved
    result = json.loads(saved)
    assert len(result["per_anatomy"]) == 60
    assert result["summary"]["all"]["paired"]["comparison"]["anatomies"] == 58


def _copy_inputs(tmp_path):
    shutil.copytree(ROOT / "research", tmp_path / "research")
    for bundle in ("results/m6_phase_a", "results/m6_phase_b"):
        shutil.copytree(ROOT / bundle, tmp_path / bundle)


def test_changed_saved_error_is_rejected(tmp_path):
    _copy_inputs(tmp_path)
    metrics.analyze(tmp_path)
    path = tmp_path / "results/m6_phase_b/phase-b-shards/shards/Prostate3T-01-0001.json"
    record = json.loads(path.read_text())
    record["known_error_mm"][0] += 1.0
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="manifest"):
        metrics.analyze(tmp_path)


def test_missing_anatomy_is_rejected(tmp_path):
    _copy_inputs(tmp_path)
    (tmp_path / "results/m6_phase_a/phase-a-shards/shards/Prostate3T-01-0002.json").unlink()
    with pytest.raises(ValueError, match="cohort"):
        metrics.analyze(tmp_path)


def test_check_flag_fails_on_stale_result(tmp_path, capsys):
    _copy_inputs(tmp_path)
    output = tmp_path / metrics.DEFAULT_OUTPUT
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(metrics.render(metrics.analyze(tmp_path)))
    assert metrics.main([str(tmp_path), "--check"]) == 0
    assert "MATCH:" in capsys.readouterr().out
    output.write_text(output.read_text().replace('"anatomies": 58', '"anatomies": 57', 1))
    assert metrics.main([str(tmp_path), "--check"]) == 1
    assert "MISMATCH:" in capsys.readouterr().err


def test_spearman_ties_match_scipy():
    errors = [1.0, 2.0, 2.0, 5.0, 3.0, 3.0]
    scores = [0.5, 0.5, 0.1, 0.9, 0.9, 0.3]
    expected = spearmanr(scores, errors).statistic
    assert metrics.spearman(errors, scores) == pytest.approx(expected, abs=1e-12)


def test_paired_counts_keep_ties_separate():
    def row(spread, ice):
        return {
            "spread": {"excess_aurc_mm": spread, "normalized_aurc": spread},
            "ice": {"excess_aurc_mm": ice, "normalized_aurc": ice},
        }

    result = metrics._paired([row(0.1, 0.2), row(0.3, 0.2), row(0.2, 0.2)])
    assert result["anatomies_spread_ranks_better"] == 1
    assert result["anatomies_ice_ranks_better"] == 1
    assert result["anatomies_tied"] == 1
