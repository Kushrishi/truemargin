"""Runner logic for the pancreatic development gates, on fake data only."""

import importlib.util
import json
from pathlib import Path

import numpy as np

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/pancreas_contour_dev.py"
spec = importlib.util.spec_from_file_location("pancreas_dev", SCRIPT)
dev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dev)


def _organ(points, total, eligible=True, iqr=0.5):
    return {
        "scored_points": points,
        "sum_distance_mm": total,
        "eligible": eligible,
        "missed_points": 30,
        "spread_iqr_mm": iqr,
    }


def _write_scores(work, rigid_mm, cand_mm, iqr=0.5):
    (work / "scores").mkdir(parents=True)
    for n in range(20):
        p = f"Pancreas-CT-CB_{n // 2:03d}_cbct{n % 2 + 1}"
        rec = {
            "pair": p,
            "rigid": {
                "failed": False,
                **{o: _organ(100, 100 * rigid_mm, iqr=None) for o in dev.ORGANS},
            },
            "elastix": {
                "failed": False,
                **{o: _organ(100, 100 * cand_mm, iqr=iqr) for o in dev.ORGANS},
            },
        }
        (work / "scores" / f"{p}.json").write_text(json.dumps(rec))
        folder = work / "elastix" / p
        folder.mkdir(parents=True)
        (folder / "ensemble.json").write_text(
            json.dumps({"member_sha256": [str(k) for k in range(9)]})
        )


def test_gates_pass_when_candidate_clearly_better(tmp_path):
    _write_scores(tmp_path, rigid_mm=6.0, cand_mm=3.0)
    r = dev.gates(tmp_path, tmp_path / "g.json")
    assert r["chosen"] == "elastix"
    assert r["accuracy_gate"]["met"] and r["non_degeneracy_gate"]["met"]
    assert r["outcome"].startswith("pass")


def test_gates_stop_when_gain_below_25_percent(tmp_path):
    _write_scores(tmp_path, rigid_mm=6.0, cand_mm=5.0)
    r = dev.gates(tmp_path, tmp_path / "g.json")
    assert not r["accuracy_gate"]["b_ge_25pct"]
    assert r["outcome"].startswith("stop")


def test_gates_stop_when_spread_degenerate(tmp_path):
    _write_scores(tmp_path, rigid_mm=6.0, cand_mm=3.0, iqr=0.0)
    r = dev.gates(tmp_path, tmp_path / "g.json")
    assert not r["non_degeneracy_gate"]["met"] and r["outcome"].startswith("stop")


def test_register_checkpoints_and_stops(tmp_path, monkeypatch):
    devroot = tmp_path / "dev"
    (devroot / "Pancreas-CT-CB_003").mkdir(parents=True)
    work = tmp_path / "work"
    calls = []
    pair = {"fixed": np.zeros((4, 5, 6), np.float32)}
    monkeypatch.setattr(dev, "load_pair", lambda p, s: pair)
    monkeypatch.setattr(dev, "_single_thread_metric", lambda: None)

    def fake_member(candidate, pair_, k, work_):
        calls.append(k)
        if len(calls) == 4:
            (work / "STOP").write_text("")
        return np.full((3, 4, 5, 6), 0.1 * (k + 1))

    monkeypatch.setattr(dev, "_member", fake_member)
    assert dev.register("elastix", devroot, work) == 2
    assert calls == [0, 1, 2, 3]
    (work / "STOP").unlink()
    assert dev.register("elastix", devroot, work) == 0
    assert calls[4:9] == [4, 5, 6, 7, 8]
    out = work / "elastix" / "Pancreas-CT-CB_003_cbct1"
    assert (out / "ensemble.npz").exists() and not list(out.glob("member*.npy"))
    info = json.loads((out / "ensemble.json").read_text())
    assert len(set(info["member_sha256"])) == 9 and info["failed_members"] == []
