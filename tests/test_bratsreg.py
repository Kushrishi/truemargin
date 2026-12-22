"""BraTS-Reg equal-cost study: loader, readings, scoring and comparisons on synthetic data."""

from __future__ import annotations

import importlib.util
import json
import zipfile
from pathlib import Path

import numpy as np
import pytest

from truemargin import bratsreg as br
from truemargin import elastix_backbone as eb
from truemargin import equivariance as eq
from truemargin import unigradicon_backbone as ub

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


STUDY = _load("bratsreg_study")
COMPARE = _load("bratsreg_compare")


def _names(case: int, drop: str | None = None) -> list[str]:
    stem = f"BraTSReg_Training_Data_v3/BraTSReg_{case:03d}/BraTSReg_{case:03d}"
    names = [
        f"{stem}_00_0000_t1ce.nii.gz",
        f"{stem}_00_0000_t1.nii.gz",
        f"{stem}_01_0120_t1ce.nii.gz",
        f"{stem}_01_0120_flair.nii.gz",
        f"{stem}_00_0000_landmarks.csv",
        f"{stem}_01_0120_landmarks.csv",
    ]
    return [n for n in names if drop is None or drop not in n]


def test_listing_picks_t1ce_and_landmarks_and_excludes_incomplete_cases():
    names = _names(1) + _names(2, drop="_01_0120_landmarks") + ["__MACOSX/._x", "readme.txt"]
    cases, excluded = br.cases_from_listing(names)
    assert [c.case for c in cases] == ["BraTSReg_001"]
    c = cases[0]
    assert c.fixed_image.endswith("_01_0120_t1ce.nii.gz")
    assert c.moving_image.endswith("_00_0000_t1ce.nii.gz")
    assert c.fixed_landmarks.endswith("_01_0120_landmarks.csv")
    assert c.moving_landmarks.endswith("_00_0000_landmarks.csv")
    assert set(excluded) == {"BraTSReg_002"}


def test_landmark_csv_with_and_without_header_and_pairing():
    ids, v = br.read_landmarks("Landmark, X, Y, Z\n1, 10, 20, 30\n2, 11.5, 21, 31\n")
    assert ids == ["1", "2"] and v.tolist() == [[10, 20, 30], [11.5, 21, 31]]
    ids2, v2 = br.read_landmarks("5,1,2,3\n6,4,5,6\n")
    assert ids2 == ["5", "6"] and v2[1].tolist() == [4, 5, 6]
    _, v3 = br.read_landmarks("x,y,z\n1,2,3\n")
    assert v3.tolist() == [[1, 2, 3]]
    fixed, moving = br.pair((["1", "2"], v), (["2", "1"], v[::-1].copy()))
    assert np.array_equal(fixed, moving)
    with pytest.raises(ValueError):
        br.pair((["1", "2"], v), (["a"], v[:1]))


def test_readings_map_to_zero_based_indices():
    sitk = pytest.importorskip("SimpleITK")
    image = sitk.Image(10, 12, 8, sitk.sitkFloat32)
    image.SetSpacing((1.0, 1.0, 1.0))
    image.SetOrigin((-5.0, 3.0, 2.0))
    v = np.array([[1.0, 2.0, 3.0]])
    assert br.to_index(v, "voxel0").tolist() == [[1, 2, 3]]
    assert br.to_index(v, "voxel1").tolist() == [[0, 1, 2]]
    assert np.allclose(br.to_index(v, "physical", image), [[6.0, -1.0, 1.0]])


def test_admissible_readings_need_95_percent_in_both_scans():
    counts = {
        "voxel0": {"fixed_hits": 96, "moving_hits": 94, "landmarks": 100},
        "voxel1": {"fixed_hits": 97, "moving_hits": 99, "landmarks": 100},
        "physical": {"fixed_hits": 100, "moving_hits": 100, "landmarks": 100},
    }
    assert br.admissible_readings(counts) == ["voxel1", "physical"]
    arr = np.zeros((4, 4, 4))
    arr[1, 2, 3] = 1.0
    assert br.brain_hits(np.array([[3.2, 2.0, 1.0], [0, 0, 0], [9, 9, 9]]), arr) == 1


def test_translation_offsets_are_the_published_members_and_offset9_is_frozen():
    shape, spacing = (155, 240, 240), (1.0, 1.0, 1.0)
    d = br.arm_offsets("translation9", shape, spacing)
    for k in range(br.MEMBERS):
        v = eq.perturbation("translation", k, shape, spacing)
        assert np.allclose(d[k], -v[:, 0, 0, 0])
    assert np.all(np.abs(d) <= 0.01 * np.array([240, 240, 155]) + 1e-12)
    assert np.array_equal(br.arm_offsets("offset9", shape, spacing), eb.OFFSETS_MM)


def test_backbone_rejects_wrong_offset_shape():
    with pytest.raises(ValueError):
        ub.run_unigradicon_ensemble(
            None,
            np.zeros((2, 2, 2)),
            np.zeros((2, 2, 2)),
            spacing=(1, 1, 1),
            crop_diagonal_mm=10.0,
            offsets_mm=np.zeros((3, 3)),
        )


def _volume(shape=(20, 24, 22)):
    rng = np.random.default_rng(0)
    arr = np.zeros(shape, dtype=np.float32)
    arr[2:-2, 2:-2, 2:-2] = rng.uniform(1, 2, (shape[0] - 4, shape[1] - 4, shape[2] - 4))
    return arr


def _fake_ensemble(shift_xyz):
    """Forward field = shift (+ per-member noise), reverse = -shift: a perfect translation."""

    def run(fixed, moving, spacing, diagonal, offsets):
        assert offsets.shape == (9, 3)
        shape = fixed.shape
        rng = np.random.default_rng(1)
        fwd = [
            np.stack([np.full(shape, s + rng.normal(0, 0.1)) for s in shift_xyz]) for _ in range(9)
        ]
        rev = [np.stack([np.full(shape, -s) for s in shift_xyz]) for _ in range(9)]
        f_mean, f_sigma = np.mean(fwd, axis=0), np.std(fwd, axis=0).mean(axis=0)
        f_mean = f_mean + 0.02 * np.indices(shape)[::-1]  # landmark errors differ
        r_mean = np.mean(rev, axis=0)
        reasons = ("ok",) * 9
        return (
            ub.DirectionResult(
                True, f_mean, f_sigma + np.linspace(0, 1, f_sigma.size).reshape(shape), reasons, ()
            ),
            ub.DirectionResult(True, r_mean, np.zeros(shape), reasons, ()),
            [0.0] * 9,
        )

    return run


def _write_case(folder: Path, case: int, shift):
    sitk = pytest.importorskip("SimpleITK")
    arr = _volume()
    names = _names(case)
    files = {}
    for n in names:
        p = folder / n
        p.parent.mkdir(parents=True, exist_ok=True)
        if n.endswith(".nii.gz"):
            sitk.WriteImage(sitk.GetImageFromArray(arr), str(p))
        files[n] = p
    fixed_pts = np.array([[5.0, 6, 7], [8, 9, 10], [10, 12, 8], [12, 7, 9], [6, 14, 11]])
    moving_pts = fixed_pts + np.asarray(shift)
    for scan, pts in (("_01_0120_", fixed_pts), ("_00_0000_", moving_pts)):
        n = next(x for x in names if scan in x and x.endswith(".csv"))
        files[n].write_text(
            "Landmark,X,Y,Z\n" + "".join(f"{i+1},{a},{b},{c}\n" for i, (a, b, c) in enumerate(pts))
        )
    return names


def test_zip_list_qualify_case_and_compare_end_to_end(tmp_path):
    pytest.importorskip("SimpleITK")
    pytest.importorskip("scipy")
    shift = (1.0, -2.0, 0.5)
    src = tmp_path / "src"
    names = []
    for case in (1, 2, 3, 4, 5):
        names += _write_case(src, case, shift)
    archive_path = tmp_path / "data.zip"
    with zipfile.ZipFile(archive_path, "w") as z:
        for n in names:
            z.write(src / n, n)
    with zipfile.ZipFile(archive_path) as z:
        cases, excluded = br.cases_from_listing(z.namelist())
        assert len(cases) == 5 and not excluded
        files = {c.case: c for c in cases}
        q = STUDY.qualify(z, files, tmp_path)
        assert q["admissible"][0] == "voxel0" and q["primary"] == "voxel0"
        assert q["cases"]["BraTSReg_001"]["landmarks"] == 5
        work = tmp_path / "w"
        work.mkdir()
        records = []
        for case, cf in files.items():
            data = STUDY.load_case(z, cf, work)
            rec = STUDY.run_case(data, ["voxel0"], _fake_ensemble(shift))
            rec["case"] = case
            records.append(rec)
    r0 = records[0]
    assert r0["status"] == "complete"
    s = r0["readings"]["voxel0"]
    assert s["landmarks"] == 5
    assert s["mean_error_mm"]["offset9"] < 0.5
    assert abs(s["mean_error_mm"]["identity"] - float(np.linalg.norm(shift))) < 1e-9
    assert set(s["scores"]) == set(br.SCORES)
    text = json.dumps(records)
    assert "fixed_raw" not in text and "u_mean" not in text
    result = COMPARE.analyse(records, q)
    assert result["registration_usable"] is True
    assert result["readings"]["voxel0"]["cases_complete"] == 5
    assert result["h1_verdict"] in {"truemargin_first", "tian_first", "no_difference_shown"}


def _summary(rhos: dict[str, float], err: dict[str, float]) -> dict:
    return {
        "landmarks": 20,
        "scores": {k: {"rho": v, "landmarks_used": 20} for k, v in rhos.items()},
        "mean_error_mm": err,
    }


def test_compare_verdicts_and_reading_agreement():
    rng = np.random.default_rng(3)
    records = []
    for i in range(40):
        base = rng.uniform(0.3, 0.6)
        rhos = {
            "tian9": base,
            "tm9": base + 0.1 + rng.normal(0, 0.01),
            "tm9_spread": base,
            "tian9_combined": base + 0.05,
        }
        err = {"identity": 5.0, "offset9": 2.0, "translation9": 2.1}
        records.append(
            {
                "case": f"c{i}",
                "status": "complete",
                "readings": {
                    "voxel0": _summary(rhos, err),
                    "voxel1": _summary({**rhos, "tm9": base - 0.1}, err),
                },
            }
        )
    one = COMPARE.analyse(records, {"admissible": ["voxel0"], "primary": "voxel0"})
    assert one["h1_verdict"] == "truemargin_first"
    assert one["readings"]["voxel0"]["ranking"]["S2"]["verdict"] == "second_better"
    two = COMPARE.analyse(records, {"admissible": ["voxel0", "voxel1"], "primary": "voxel0"})
    assert two["h1_verdict"] == "no_difference_shown" and two["h1_readings_agree"] is False
    low_gain = {"identity": 1.0, "offset9": 2.0, "translation9": 2.0}
    bad = []
    for r in records:
        rhos = {k: v["rho"] for k, v in r["readings"]["voxel0"]["scores"].items()}
        bad.append({**r, "readings": {"voxel0": _summary(rhos, low_gain)}})
    gate = COMPARE.analyse(bad, {"admissible": ["voxel0"], "primary": "voxel0"})
    assert gate["registration_usable"] is False


def test_accuracy_verdict_lower_error_is_better():
    """Error differences: second minus first below zero means the second is more accurate."""
    compare = COMPARE
    lower = [-1.0 - 0.01 * i for i in range(30)]
    acc = compare.paired(lower, better=30, lower_is_better=True)
    assert acc["verdict"] == "second_better"
    assert compare.paired([-d for d in lower], better=0, lower_is_better=True)["verdict"] == (
        "first_better"
    )
    # Rho differences keep higher-is-better.
    assert compare.paired([-d for d in lower], better=30)["verdict"] == "second_better"


def test_accuracy_labels_in_compare_reading():
    compare = COMPARE
    records = []
    for i in range(30):
        scores = {k: {"rho": 0.3} for k in ("tian9", "tm9", "tm9_spread", "tian9_combined")}
        records.append(
            {
                "case": f"c{i}",
                "status": "complete",
                "readings": {
                    "physical": {
                        "landmarks": 8,
                        "scores": scores,
                        "mean_error_mm": {
                            "identity": 4.0 + 0.01 * i,
                            "offset9": 2.0,
                            "translation9": 2.0,
                        },
                    }
                },
            }
        )
    acc = compare.compare_reading(records, "physical")["accuracy"]
    # identity has the higher error, so the first (the network arm) is better.
    assert acc["identity_minus_offset9"]["verdict"] == "first_better"
    assert acc["identity_minus_offset9"]["second_better_cases"] == 0
