"""The truemargin command, script --help, and one-line errors on bad input."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from truemargin import __version__, cli
from truemargin.scripting import require_records

ROOT = Path(__file__).resolve().parents[1]


def _script(name):
    spec = importlib.util.spec_from_file_location(f"cli_test_{name}", ROOT / "scripts" / name)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_version(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == f"truemargin {__version__}"


def test_python_dash_m_runs_the_cli():
    done = subprocess.run(
        [sys.executable, "-m", "truemargin", "--version"], capture_output=True, text=True
    )
    assert done.returncode == 0
    assert done.stdout.strip() == f"truemargin {__version__}"


def test_no_command_prints_help_and_exits_2(capsys):
    assert cli.main([]) == 2
    assert "COMMAND" in capsys.readouterr().out


def test_check_passes_on_the_saved_results(capsys, monkeypatch):
    monkeypatch.chdir(ROOT)
    assert cli.main(["check"]) == 0
    out = capsys.readouterr().out.splitlines()
    assert len([line for line in out if line.startswith("OK ")]) == len(cli.CHECKS)
    assert out[-1] == f"{len(cli.CHECKS)} of {len(cli.CHECKS)} checks passed"


def test_check_json(capsys):
    assert cli.main(["check", "--json", "--root", str(ROOT)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is True
    assert [c["check"] for c in payload["checks"]] == [c[0] for c in cli.CHECKS]


def test_check_reports_a_failure(tmp_path, capsys, monkeypatch):
    (tmp_path / "trust").mkdir()
    (tmp_path / "trust" / "check.py").write_text("")
    (tmp_path / "results").mkdir()
    (tmp_path / "scripts").mkdir()
    (tmp_path / "scripts" / "bad.py").write_text(
        "import sys\ndef main(argv):\n    print('stale result', file=sys.stderr)\n    return 1\n"
    )
    monkeypatch.setattr(cli, "CHECKS", (("bad", "scripts/bad.py", "main", ()),))
    assert cli.main(["check", "-q", "--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "FAIL bad" in out and "stale result" in out


def test_check_outside_a_checkout_exits_2(tmp_path, capsys):
    assert cli._repo_root(tmp_path) is None
    with pytest.raises(SystemExit) as exc:
        cli.main(["check", "--root", str(tmp_path)])
    assert exc.value.code == 2
    assert "is not a TrueMargin checkout" in capsys.readouterr().err


def test_quiet_and_verbose_conflict():
    with pytest.raises(SystemExit) as exc:
        cli.main(["check", "-q", "-v"])
    assert exc.value.code == 2


def test_trust_wraps_trust_check(capsys):
    assert cli.main(["trust", "--root", str(ROOT)]) == 0
    assert "results checked against their sources" in capsys.readouterr().out
    assert cli.main(["trust", "-q", "--root", str(ROOT)]) == 0
    assert capsys.readouterr().out == ""


def test_demo_summary_json_and_figure(tmp_path, capsys):
    pytest.importorskip("SimpleITK")
    figure = tmp_path / "demo.png"
    assert cli.main(["demo", "--json", "--figure", str(figure)]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["members"] == 9
    assert payload["image_size"] == [64, 64]
    assert -1.0 <= payload["spearman_spread_vs_error"] <= 1.0
    assert payload["median_error_px"] < payload["median_true_displacement_px"]
    assert figure.stat().st_size > 0


def test_demo_pair_shapes():
    from truemargin import demo

    fixed, moving, field = demo.synthetic_pair(seed=1)
    assert fixed.shape == moving.shape == (demo.SIZE, demo.SIZE)
    assert field.shape == (2, demo.SIZE, demo.SIZE)
    assert np.isfinite(field).all()
    assert not np.allclose(fixed, moving)


@pytest.mark.parametrize(
    "script",
    [
        "15_ensemble_perturbation_sensitivity.py",
        "16_registration_convergence_sensitivity.py",
        "17_initialization_ensemble_sensitivity.py",
        "18_hyperparameter_ensemble_sensitivity.py",
    ],
)
def test_study_scripts_answer_help_without_running(script):
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), "--help"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert done.returncode == 0
    assert done.stdout.startswith("usage:")
    assert "===" not in done.stdout  # the study banner was not printed


def test_require_records(tmp_path):
    (tmp_path / "ldq_1.json").write_text("{}")
    assert require_records(tmp_path) == [tmp_path / "ldq_1.json"]
    with pytest.raises(SystemExit) as exc:
        require_records(tmp_path / "missing")
    assert exc.value.code == 2
    with pytest.raises(SystemExit) as exc:
        require_records(tmp_path, "abd_*.json")
    assert exc.value.code == 2


@pytest.mark.parametrize(
    "name, argv",
    [
        ("abdomen_liver_transfer.py", ["--lung", "{d}", "--target", "{d}", "--out", "{o}"]),
        ("learned_vs_constant.py", ["develop", "{d}", "--out", "{o}"]),
        ("learned_vs_constant.py", ["test", "--target", "{d}", "--out", "{o}"]),
        ("closure_test.py", ["develop", "{d}", "--out", "{o}"]),
        ("open_lung_analyze.py", ["{d}", "--out", "{o}"]),
        ("open_lung_backbone_compare.py", ["{d}", "{d}", "--out", "{o}"]),
    ],
)
@pytest.mark.parametrize("missing", [True, False])
def test_scripts_refuse_a_missing_or_empty_input_folder(tmp_path, capsys, name, argv, missing):
    folder = tmp_path / ("missing" if missing else "empty")
    if not missing:
        folder.mkdir()
    out = tmp_path / "result.json"
    argv = [a.format(d=folder, o=out) for a in argv]
    with pytest.raises(SystemExit) as exc:
        _script(name).main(argv)
    assert exc.value.code == 2
    err = capsys.readouterr().err.strip()
    assert len(err.splitlines()) == 1 and "error:" in err
    assert not out.exists()


def test_verifiers_print_one_ok_line_and_json_on_request(capsys):
    for name, root in (
        ("verify_m6_phase_a_result.py", "results/m6_phase_a"),
        ("verify_m6_phase_b_result.py", "results/m6_phase_b"),
    ):
        module = _script(name)
        assert module.run([str(ROOT / root)]) == 0
        out = capsys.readouterr().out
        assert out.startswith("OK ") and len(out.splitlines()) == 1
        assert module.run([str(ROOT / root), "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["patient_shards_verified"] == 30


def test_verifiers_and_checkers_give_one_line_on_a_bad_path(tmp_path, capsys):
    cases = [
        (_script("verify_m6_phase_a_result.py").run, [str(tmp_path)]),
        (_script("verify_m6_phase_b_result.py").run, [str(tmp_path)]),
        (_script("ranking_metrics.py").main, [str(tmp_path), "--check"]),
        (_script("open_lung_report.py").main, [str(ROOT / "README.md"), "--check"]),
    ]
    for entry, argv in cases:
        assert entry(argv) == 2
        err = capsys.readouterr().err.strip()
        assert len(err.splitlines()) == 1 and "error:" in err


def test_open_lung_report_warns_when_check_ignores_figure(tmp_path, capsys, monkeypatch):
    monkeypatch.chdir(ROOT)
    report = _script("open_lung_report.py")
    figure = tmp_path / "figure.png"
    argv = ["results/open_lung/summary.json", "--check", "--figure", str(figure)]
    assert report.main(argv) == 0
    captured = capsys.readouterr()
    assert "--figure is ignored with --check" in captured.err
    assert captured.out.startswith("OK ")
    assert not figure.exists()


def test_quick_start_shows_every_saved_result_check():
    page = (ROOT / "docs" / "guide" / "quickstart.md").read_text(encoding="utf-8")
    assert f"{len(cli.CHECKS)} of {len(cli.CHECKS)} checks passed" in page
    assert page.count("\nOK   ") == len(cli.CHECKS)
