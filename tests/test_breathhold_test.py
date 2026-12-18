"""Fresh-test scoring and analysis of docs/breathhold_elastix_protocol.md on synthetic fields."""

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

from truemargin import breathhold as bh

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location(
    "breathhold_test", ROOT / "scripts" / "breathhold_test.py"
)
bt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bt)


def _fake(tmp_path, monkeypatch, case="054", n=40):
    shape = (16, 16, 16)
    rng = np.random.default_rng(1)
    pair = dict(
        image1=np.zeros(shape, np.float32),
        image2=np.zeros(shape, np.float32),
        mask1=np.ones(shape, bool),
        mask2=np.ones(shape, bool),
    )
    monkeypatch.setattr(bt, "_pair", lambda *a, **k: pair)
    monkeypatch.setattr(bt, "frozen_setting", lambda: "par0049")
    # landmarks in 1 mm indices; truth is a 3 mm x shift plus noise that the spread tracks
    fixed = rng.uniform(4, 26, (n, 3))
    noise = rng.normal(0, 1, (n, 3)) * np.linspace(0.1, 3, n)[:, None]
    moving = fixed + [3.0, 0, 0] + noise
    monkeypatch.setattr(bt, "landmarks", lambda p: {str(int(case)): np.hstack([fixed, moving])})
    fields = tmp_path / "fields"
    fields.mkdir(parents=True)
    sigma = np.zeros(shape, np.float32)
    # spread grows with x, matching the noise ramp only loosely
    sigma[:] = np.linspace(0, 2, shape[2])[None, None, :]
    failing = {"par0011+mask", "par0011+affine+mask"}  # failed in tuning, never registered
    monkeypatch.setattr(
        bt, "eligible_settings", lambda: [s.name for s in bh.SETTINGS if s.name not in failing]
    )
    for s in bh.SETTINGS:
        if s.name in failing:
            continue
        u = np.zeros((3, *shape), np.float32)
        u[0] = 3.0 if s.name == "par0049" else 2.0
        np.savez_compressed(fields / f"{case}_{s.name}_forward.npz", u_mean=u, sigma=sigma)
        np.savez_compressed(fields / f"{case}_{s.name}_reverse.npz", u_mean=-u * 0.9)
        cd = dict(cd3_mm=1.0 if s.name == "par0049" else 2.0, cd2=1.0)
        (fields / f"{case}_{s.name}_forward.json").write_text(
            json.dumps(dict(complete=True, cd=cd))
        )
        (fields / f"{case}_{s.name}_reverse.json").write_text(json.dumps(dict(complete=True)))
    return fields


def test_score_and_analyze_end_to_end(tmp_path, monkeypatch):
    recs = tmp_path / "records"
    for case in ("054", "055", "114"):
        fields = _fake(tmp_path / case, monkeypatch, case)
        r = bt.score(case, fields, {}, Path("unused"), recs)
        assert r["frozen_setting"] == "par0049" and "ranking" in r
        assert r["settings"]["par0049"]["mean_error_mm"] < r["settings"]["par0011"]["mean_error_mm"]
        assert r["settings"]["par0049"]["cd3_mm"] == 1.0
    monkeypatch.setattr(bt, "RESULT", tmp_path / "fresh.json")
    out = bt.analyze(recs, write=True)
    assert out["cases_ranked"] == 3
    h3 = out["h3_selection"]
    assert h3["cases"] == 3  # settings that failed in tuning do not drop a case from H3
    assert h3["per_case"]["054"]["cd"]["setting"] == "par0049"
    assert h3["per_case"]["054"]["oracle"]["setting"] == "par0049"
    assert set(out["by_group"]) <= {"inhale_exhale", "nlst_follow_up"}


def test_landmark_blob_check_refuses_other_bytes(tmp_path):
    import pytest

    pytest.importorskip("torch")
    p = tmp_path / "lms.pth"
    p.write_bytes(b"not the file")
    with pytest.raises(SystemExit):
        bt.landmarks(p)
