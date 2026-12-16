"""Tests for the DIR-Lab COPDgene loader (docs/combined_ranker_protocol.md).

Synthetic packets only: the real packets never enter Git or CI.
"""

from __future__ import annotations

import hashlib
import importlib.util
import zipfile
from pathlib import Path

import numpy as np
import pytest

from truemargin import dirlab_copd as dc

ROOT = Path(__file__).resolve().parents[1]


def test_frozen_packets_and_geometry():
    assert dc.CASES == tuple(f"copd{n}" for n in range(1, 11))
    assert set(dc.ARCHIVE_SHA256) == set(dc.ARCHIVE_BYTES) == set(dc.GEOMETRY) == set(dc.CASES)
    assert dc.ARCHIVE_SHA256["copd1"].startswith("6f82be95")
    assert dc.ARCHIVE_SHA256["copd10"].endswith("2b262")
    assert dc.ARCHIVE_BYTES["copd5"] == 70100268
    assert dc.GEOMETRY["copd2"] == ((512, 512, 102), (0.645, 0.645, 2.5))
    assert all(size[:2] == (512, 512) and sp[2] == 2.5 for size, sp in dc.GEOMETRY.values())
    assert (dc.FIXED, dc.MOVING) == ("eBH", "iBH")


def test_select_members_by_name_and_size():
    n = dc.expected_bytes("copd1")
    infos = [
        ("copd1/copd1_eBHCT.img", n),
        ("copd1/copd1_iBHCT.img", n),
        ("copd1/copd1_300_eBH_xyz_r1.txt", 9000),
        ("copd1/copd1_300_iBH_xyz_r1.txt", 9000),
        ("__MACOSX/copd1/._copd1_eBHCT.img", 120),
        ("copd1/readme.pdf", 1000),
    ]
    got = dc.select_members("copd1", infos)
    assert got["eBH_img"].endswith("eBHCT.img") and got["iBH_txt"].endswith("iBH_xyz_r1.txt")
    with pytest.raises(ValueError, match="bytes"):
        dc.select_members("copd1", [("copd1_eBHCT.img", n - 2), *infos[1:4]])
    with pytest.raises(ValueError, match="expected one"):
        dc.select_members("copd1", infos[:3])


def test_decode_is_little_endian_x_fastest(monkeypatch):
    monkeypatch.setitem(dc.GEOMETRY, "copd1", ((4, 3, 2), (1.0, 1.0, 2.5)))
    values = np.arange(24, dtype="<i2") - 5
    out = dc.decode(values.tobytes(), "copd1")
    assert out.shape == (2, 3, 4)
    assert out[1, 2, 3] == values[-1] and out[0, 0, 1] == values[1]
    with pytest.raises(ValueError):
        dc.decode(values.tobytes()[:-2], "copd1")


def test_rows_to_mm_subtracts_one_then_scales():
    rows = np.tile([[1.0, 1.0, 1.0]], (dc.LANDMARKS, 1))
    rows[1] = [11.0, 21.0, 3.0]
    mm = dc.rows_to_mm(rows, "copd1")
    assert np.allclose(mm[0], 0.0)
    assert np.allclose(mm[1], [10 * 0.625, 20 * 0.625, 2 * 2.5])


def test_parse_landmarks_needs_300_rows():
    text = "\n".join("1\t2\t3" for _ in range(dc.LANDMARKS))
    assert dc.parse_landmarks(text).shape == (dc.LANDMARKS, 3)
    with pytest.raises(ValueError):
        dc.parse_landmarks("1 2 3\n")


def _packet(tmp_path: Path, monkeypatch) -> Path:
    monkeypatch.setitem(dc.GEOMETRY, "copd3", ((8, 6, 5), (0.6, 0.6, 2.5)))
    rng = np.random.default_rng(0)
    path = tmp_path / "copd3.zip"
    with zipfile.ZipFile(path, "w") as archive:
        for phase in ("eBH", "iBH"):
            image = rng.integers(-1000, 400, size=(5, 6, 8)).astype("<i2")
            archive.writestr(f"copd3/copd3_{phase}CT.img", image.tobytes())
            rows = np.column_stack(
                [
                    rng.integers(1, 9, dc.LANDMARKS),
                    rng.integers(1, 7, dc.LANDMARKS),
                    rng.integers(1, 6, dc.LANDMARKS),
                ]
            )
            archive.writestr(
                f"copd3/copd3_300_{phase}_xyz_r1.txt",
                "\n".join("\t".join(str(v) for v in r) for r in rows),
            )
    data = path.read_bytes()
    monkeypatch.setitem(dc.ARCHIVE_BYTES, "copd3", len(data))
    monkeypatch.setitem(dc.ARCHIVE_SHA256, "copd3", hashlib.sha256(data).hexdigest())
    return path


def test_load_case_on_a_synthetic_packet(tmp_path, monkeypatch):
    pytest.importorskip("SimpleITK")
    _packet(tmp_path, monkeypatch)
    loaded = dc.load_case("copd3", tmp_path)
    assert loaded["fixed"].GetSize() == (8, 6, 5)
    assert loaded["fixed"].GetSpacing() == pytest.approx((0.6, 0.6, 2.5))
    assert loaded["fixed_points"]["primary"].shape == (dc.LANDMARKS, 3)
    assert loaded["source_frames"]["fixed_phase"] == "eBH"
    assert "copd3.zip" in loaded["files_sha256"]


def test_wrong_packet_is_refused(tmp_path, monkeypatch):
    _packet(tmp_path, monkeypatch)
    monkeypatch.setitem(dc.ARCHIVE_SHA256, "copd3", "0" * 64)
    with pytest.raises(ValueError, match="SHA-256"):
        dc.verify_archive(tmp_path, "copd3")


def test_check_opens_no_member(tmp_path, monkeypatch):
    """``check`` lists names and sizes only; a packet with a bad image size is excluded."""
    _packet(tmp_path, monkeypatch)
    spec = importlib.util.spec_from_file_location("copd_study", ROOT / "scripts" / "copd_study.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setenv("TRUEMARGIN_COPD_ARCHIVES", str(tmp_path))
    opened: list[str] = []
    real_open = zipfile.ZipFile.open

    def spy(self, name, *args, **kwargs):
        opened.append(str(name))
        return real_open(self, name, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, "open", spy)
    out = module.check()
    assert out["copd3"]["status"] == "ok"
    assert out["copd1"]["status"].startswith("excluded")
    assert opened == []
