"""DIR-Lab study loader and analysis wiring, on synthetic packets and records."""

import importlib.util
import json
import sys
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import pytest

from truemargin import dirlab_study as ds
from truemargin.dirlab import case_geometry

ROOT = Path(__file__).resolve().parents[1]


def _script():
    path = ROOT / "scripts" / "dirlab_study.py"
    spec = importlib.util.spec_from_file_location("dirlab_study_script", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules["dirlab_study_script"] = module
    spec.loader.exec_module(module)
    return module


NAMES = [
    "Case1Pack/Images/case1_T00_s.img",
    "Case1Pack/Images/case1_T50_s.img",
    "Case1Pack/ExtremePhases/Case1_300_T00_xyz.txt",
    "Case1Pack/ExtremePhases/Case1_300_T50_xyz.txt",
    "Case1Pack/Sampled4D/case1_4D-75_T00.txt",
    "Case1Pack/Sampled4D/case1_4D-75_T50.txt",
    "Case1Pack/Sampled4D/case1_4D-75_T10.txt",
]


def test_landmark_members_picks_the_extreme_phase_files_by_name():
    got = ds.landmark_members(NAMES)
    assert got == {
        "T50": "Case1Pack/ExtremePhases/Case1_300_T50_xyz.txt",
        "T00": "Case1Pack/ExtremePhases/Case1_300_T00_xyz.txt",
    }


@pytest.mark.parametrize(
    "names",
    [
        [n for n in NAMES if "300_T50" not in n],
        NAMES + ["Case1Pack/copy/Case1_300_T50_xyz.txt"],
    ],
)
def test_landmark_members_refuses_missing_or_ambiguous(names):
    with pytest.raises(ValueError):
        ds.landmark_members(names)


def test_parse_landmarks_and_convention():
    rows = np.tile([[1, 1, 1]], (300, 1)).astype(float)
    rows[1] = [2, 3, 4]
    text = "\n".join("\t".join(str(int(v)) for v in r) for r in rows) + "\n\n"
    parsed = ds.parse_landmarks(text)
    mm = ds.rows_to_mm(parsed, "case1")
    np.testing.assert_allclose(mm[0], [0, 0, 0])
    np.testing.assert_allclose(mm[1], [0.97, 1.94, 7.5])
    with pytest.raises(ValueError):
        ds.parse_landmarks("1 2 3\n")
    with pytest.raises(ValueError):
        ds.parse_landmarks("1 2\n" * 300)


def test_primary_cases_leave_out_case7():
    assert "case7" not in ds.PRIMARY_CASES and len(ds.PRIMARY_CASES) == 9
    assert set(ds.ARCHIVE_SHA256) == set(ds.CASES)
    assert ds.case_number("case10") == 10
    with pytest.raises(ValueError):
        ds.case_number("case11")


def test_load_case_from_a_synthetic_packet(tmp_path, monkeypatch):
    pytest.importorskip("SimpleITK")
    geometry = case_geometry("4DCT1")
    nbytes = geometry.expected_int16_bytes
    rng = np.random.default_rng(0)
    rows = np.column_stack([rng.integers(1, s + 1, 300) for s in geometry.size_xyz]).astype(float)
    path = tmp_path / "Case1Pack.zip"
    with ZipFile(path, "w", ZIP_DEFLATED) as archive:
        for k in range(10):
            data = np.zeros(geometry.size_xyz[::-1], dtype="<i2")
            data[0, 0, 0] = k
            assert data.nbytes == nbytes
            archive.writestr(f"Case1Pack/Images/case1_T{k}0_s.img", data.tobytes())
        for phase in ("T00", "T50"):
            text = "\n".join(" ".join(str(int(v)) for v in r) for r in rows)
            archive.writestr(f"Case1Pack/ExtremePhases/Case1_300_{phase}_xyz.txt", text)
    with pytest.raises(ValueError, match="SHA-256"):
        ds.load_case("case1", tmp_path)
    monkeypatch.setitem(ds.ARCHIVE_SHA256, "case1", ds.sha256_file(path))
    loaded = ds.load_case("case1", tmp_path)
    assert loaded["fixed"].GetSize() == geometry.size_xyz
    assert loaded["fixed"].GetSpacing() == pytest.approx(geometry.spacing_xyz_mm)
    assert loaded["fixed"].GetPixel(0, 0, 0) == 5  # T50 is fixed
    assert loaded["moving"].GetPixel(0, 0, 0) == 0  # T00 is moving
    np.testing.assert_allclose(
        loaded["fixed_points"]["primary"], (rows - 1) * np.asarray(geometry.spacing_xyz_mm)
    )
    assert len(loaded["files_sha256"]) == 3


def test_analysis_runs_the_frozen_scripts_on_dirlab_records(tmp_path):
    """Abdomen records relabelled as DIR-Lab cases stand in for real ones."""
    pytest.importorskip("sklearn")
    pytest.importorskip("SimpleITK")
    script = _script()
    source = ROOT / "results" / "abdomen_liver_elastix" / "cases"
    records = tmp_path / "work" / "records"
    records.mkdir(parents=True)
    for n in range(1, 11):
        record = json.loads((source / f"abd_case{n}.json").read_text())
        record["cohort"], record["case"] = "dirlab", f"case{n}"
        (records / f"dirlab_case{n}.json").write_text(json.dumps(record))
    case_dir = script._set_dir(tmp_path / "work", "primary_9", ds.PRIMARY_CASES)
    assert len(list(case_dir.glob("*.json"))) == 9
    result = script.analyze_set(case_dir, ds.PRIMARY_CASES)
    ranking = result["ranking"]["cohorts"]["dirlab"]
    assert ranking["missing_records"] == []
    assert result["radius_transfer"]["spread"]["cases"] == 9
    assert result["radius_transfer"]["spread"]["90"]["cases"] == 9
    assert "dirlab:primary" in result["error_predictor_v2"]["cohorts"]
    assert "dirlab:primary" in result["closure_test"]["cohorts"]
    assert "dirlab:primary" in result["learned_vs_constant"]["cohorts"]
    assert result["tre"]["cases"] == 9
    json.dumps(result, allow_nan=False)
