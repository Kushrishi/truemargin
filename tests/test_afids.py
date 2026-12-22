"""AFIDs round-trip test: fiducial files, file choice, prealignment and comparisons."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import numpy as np
import pytest

from truemargin import afids

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _fcsv(points, system="0", labels=None):
    head = (
        "# Markups fiducial file version = 4.11\n"
        f"# CoordinateSystem = {system}\n"
        "# columns = id,x,y,z,ow,ox,oy,oz,vis,sel,lock,label,desc,associatedNodeID\n"
    )
    rows = []
    for k, (x, y, z) in enumerate(points):
        label = labels[k] if labels else str(k + 1)
        rows.append(f"vtk{k},{x},{y},{z},0,0,0,1,1,1,1,{label},,")
    return head + "\n".join(rows) + "\n"


def test_fcsv_ras_becomes_lps_and_lps_is_kept():
    labels, v = afids.read_fcsv(_fcsv([(1, 2, 3)], "0"))
    assert labels == ["1"] and v.tolist() == [[-1, -2, 3]]
    _, v = afids.read_fcsv(_fcsv([(1, 2, 3)], "RAS"))
    assert v.tolist() == [[-1, -2, 3]]
    _, v = afids.read_fcsv(_fcsv([(1, 2, 3)], "LPS"))
    assert v.tolist() == [[1, 2, 3]]
    _, v = afids.read_fcsv("vtk0,1,2,3,0,0,0,1,1,1,1,1,,\n")
    assert v.tolist() == [[-1, -2, 3]]


def test_pair_by_label_and_count_check():
    pts = np.arange(96, dtype=float).reshape(32, 3)
    labels = [str(i) for i in range(1, 33)]
    t = (labels, pts)
    s = (labels[::-1], pts[::-1].copy())
    a, b = afids.pair(t, s)
    assert np.array_equal(a, b)
    with pytest.raises(ValueError):
        afids.pair(t, (labels[:5], pts[:5]))


def test_file_choice_by_name():
    fid = [
        "data/templates/tpl-MNI152NLin2009cAsym/tpl-MNI152NLin2009cAsym_desc-groundtruth_afids.fcsv",
        "data/templates/tpl-MNI152NLin2009cAsym/tpl-MNI152NLin2009cAsym_rater01_afids.fcsv",
        "data/datasets/LHSCPD/sub-087/sub-087_desc-groundtruth_afids.fcsv",
        "data/datasets/LHSCPD/sub-087/sub-087_rater01_afids.fcsv",
        "data/datasets/LHSCPD/sub-093/sub-093_rater01_afids.fcsv",
        "data/datasets/SNSX/sub-C001/sub-C001_desc-groundtruth_afids.fcsv",
    ]
    images = {
        "LHSCPD": ["sub-087/anat/sub-087_T1w.nii.gz", "sub-093/anat/sub-093_T1w.nii.gz"],
        "SNSX": [
            "sub-C001/anat/sub-C001_acq-a_T1w.nii.gz",
            "sub-C001/anat/sub-C001_acq-b_T1w.nii.gz",
        ],
    }
    assert "groundtruth" in afids.template_fiducials(fid)
    subs, excluded = afids.subjects(fid, images)
    assert [(s.cohort, s.subject) for s in subs] == [("LHSCPD", "sub-087"), ("SNSX", "sub-C001")]
    assert subs[1].image.endswith("acq-a_T1w.nii.gz")
    assert excluded == {"LHSCPD:sub-093": "fiducial_files:0"}


def _blob(shape=(40, 44, 42), shift=(0.0, 0.0, 0.0)):
    z, y, x = np.indices(shape, dtype=float)
    c = np.array(shape, dtype=float) / 2
    s = np.array(shift)[::-1]
    r2 = (
        ((z - c[0] - s[0]) / 12) ** 2
        + ((y - c[1] - s[1]) / 15) ** 2
        + ((x - c[2] - s[2]) / 10) ** 2
    )
    inner = (
        ((z - c[0] - s[0] - 3) / 4) ** 2
        + ((y - c[1] - s[1]) / 5) ** 2
        + ((x - c[2] - s[2] + 2) / 3) ** 2
    )
    return (100 * (r2 < 1) + 60 * (inner < 1)).astype(np.float32)


def test_prealign_recovers_a_translation_and_maps_points():
    sitk = pytest.importorskip("SimpleITK")
    fixed = sitk.GetImageFromArray(_blob())
    moving = sitk.GetImageFromArray(_blob(shift=(3.0, -2.0, 1.0)))
    t = afids.prealign(fixed, moving)
    p = np.array([[21.0, 22.0, 20.0]])
    mapped = np.asarray(t.TransformPoint(p[0].tolist()))
    assert np.allclose(mapped - p[0], [3.0, -2.0, 1.0], atol=0.6)
    _, back = afids.to_template(fixed, moving, t, p + [3.0, -2.0, 1.0])
    assert np.allclose(back, p, atol=0.6)


def test_compare_primary_is_round_trip_on_their_shifts():
    compare = _load("afids_compare")
    rng = np.random.default_rng(0)
    records = []
    for i in range(30):
        base = rng.uniform(0.2, 0.4)
        rhos = {"tian9": base, "tian9_combined": base + 0.1, "tm9": base, "tm9_spread": base}
        records.append(
            {
                "cohort": "LHSCPD" if i % 2 else "SNSX",
                "case": f"sub-{i}",
                "status": "complete",
                "readings": {
                    "physical": {
                        "landmarks": 32,
                        "scores": {k: {"rho": v, "landmarks_used": 32} for k, v in rhos.items()},
                        "mean_error_mm": {"identity": 4.0, "offset9": 3.0, "translation9": 3.0},
                    }
                },
            }
        )
    out = compare.analyse(records)
    assert out["primary_verdict"] == "round_trip_helps"
    assert out["registration_usable"] is True
    assert out["cohorts"]["SNSX"]["cases_complete"] == 15


def _fake_ensemble(fixed, moving, spacing, diagonal, offsets):
    from truemargin import unigradicon_backbone as ub

    shape = fixed.shape
    ramp = 0.05 * np.indices(shape)[::-1]
    sigma = np.linspace(0, 1, int(np.prod(shape))).reshape(shape)
    ok = ("ok",) * 9
    return (
        ub.DirectionResult(True, ramp, sigma, ok, ()),
        ub.DirectionResult(True, -ramp, sigma, ok, ()),
        [0.0] * 9,
    )


def test_subject_end_to_end_with_a_stand_in_network(tmp_path):
    sitk = pytest.importorskip("SimpleITK")
    pytest.importorskip("scipy")
    study = _load("afids_study")
    shift = np.array([2.0, -1.0, 1.0])
    template = sitk.GetImageFromArray(_blob())
    rng = np.random.default_rng(1)
    pts = np.column_stack(
        [rng.uniform(14, 28, 32), rng.uniform(14, 30, 32), rng.uniform(12, 26, 32)]
    )
    fid = tmp_path / "fid"
    (fid / "data/datasets/LHSCPD/sub-087").mkdir(parents=True)
    ras = pts * [-1, -1, 1]
    template_fcsv = _fcsv(ras)
    (fid / "data/datasets/LHSCPD/sub-087/sub-087_desc-groundtruth_afids.fcsv").write_text(
        _fcsv(ras - shift * [-1, -1, 1])
    )
    img = tmp_path / "img" / "ds004471" / "sub-087" / "anat"
    img.mkdir(parents=True)
    sitk.WriteImage(
        sitk.GetImageFromArray(_blob(shift=tuple(-shift))), str(img / "sub-087_T1w.nii.gz")
    )
    subject = afids.Subject(
        "LHSCPD",
        "sub-087",
        "sub-087/anat/sub-087_T1w.nii.gz",
        "data/datasets/LHSCPD/sub-087/sub-087_desc-groundtruth_afids.fcsv",
    )
    data = study.load_subject(
        template, afids.read_fcsv(template_fcsv), subject, fid, tmp_path / "img"
    )
    assert set(data["sha256"]) == {"sub-087_T1w.nii.gz", "sub-087_desc-groundtruth_afids.fcsv"}
    data.pop("sha256")
    record = study.BRATS.run_case(data, ["physical"], _fake_ensemble)
    s = record["readings"]["physical"]
    assert record["status"] == "complete" and s["landmarks"] == 32
    assert s["mean_error_mm"]["identity"] < 1.0  # prealignment undid the shift


def test_diagnosis_variants():
    path = Path(__file__).resolve().parents[1] / "scripts" / "afids_lhscpd_diagnosis.py"
    spec = importlib.util.spec_from_file_location("afids_lhscpd_diagnosis", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    fixed = np.ones((2, 2, 5))
    moving = np.array([0.0] + list(range(1, 19)) + [100.0]).reshape(2, 2, 5)
    f, m = module.variant_inputs(fixed, moving, "as_run")
    assert np.array_equal(f, fixed) and np.array_equal(m, moving)
    f, m = module.variant_inputs(fixed, moving, "clip")
    assert m.max() < 100 and np.array_equal(f, fixed)
    f, m = module.variant_inputs(fixed, moving, "both")
    assert f[moving == 0].sum() == 0 and f[moving > 0].min() == 1
