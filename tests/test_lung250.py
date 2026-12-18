"""Tests for the breath-hold setting and the Lung250M-4B fresh test
(docs/breathhold_elastix_protocol.md)."""

from __future__ import annotations

import importlib.util
import io
import pickle
import sys
import types
import zipfile
from pathlib import Path

import numpy as np
import pytest

from truemargin import elastix_backbone as eb
from truemargin import lung250 as lu

ROOT = Path(__file__).resolve().parents[1]


def _load_script(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_frozen_cases_and_groups():
    """Fails if a spent, non-CC-BY or extra pair enters the test set."""
    assert len(lu.CASES) == 15 and len(set(lu.CASES)) == 15
    assert not {"002", "008", "113"} & set(lu.CASES)
    assert set(lu.INHALE_EXHALE) | set(lu.FOLLOW_UP) == set(lu.CASES)
    assert lu.INHALE_EXHALE == ("054", "055", "056", "094", "097")
    assert lu.FOLLOW_UP == tuple(str(k) for k in range(114, 124))


def test_breathhold_files_are_pinned_and_checked(monkeypatch, tmp_path):
    """Fails if the stage order, the zoo commit or the hash check drift."""
    names = [Path(rel).name for rel, _ in eb.BREATHHOLD_FILES]
    assert names == [
        "Parameters.Par0011.affine.txt",
        "Parameters.Par0011.bspline1_s.txt",
        "Parameters.Par0011.bspline2_s.txt",
    ]
    assert eb.ZOO_COMMIT in eb.ZOO_RAW
    protocol = (ROOT / "docs" / "breathhold_elastix_protocol.md").read_text("utf-8")
    for _, sha in eb.BREATHHOLD_FILES:
        assert sha in protocol

    class _Response(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(eb.urllib.request, "urlopen", lambda *a, **k: _Response(b"(x)"))
    with pytest.raises(RuntimeError, match="hash mismatch"):
        eb.fetch_breathhold_files(tmp_path, attempts=1)


def _torch_like_file(monkeypatch, tensors: dict[str, np.ndarray]) -> bytes:
    """Write the zip layout torch.save uses, with stand-in torch classes."""
    torch = types.ModuleType("torch")
    utils = types.ModuleType("torch._utils")

    class FloatStorage:
        pass

    def _rebuild_tensor_v2(*args):  # pragma: no cover - only pickled by reference
        raise AssertionError

    FloatStorage.__module__, FloatStorage.__qualname__ = "torch", "FloatStorage"
    _rebuild_tensor_v2.__module__ = "torch._utils"
    _rebuild_tensor_v2.__qualname__ = "_rebuild_tensor_v2"
    torch.FloatStorage, utils._rebuild_tensor_v2 = FloatStorage, _rebuild_tensor_v2
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "torch._utils", utils)

    class _Tensor:
        def __init__(self, key, array):
            self.key, self.array = key, array

        def __reduce__(self):
            stride = tuple(s // 4 for s in self.array.strides)
            return (
                _rebuild_tensor_v2,
                (("storage", self.key, self.array), 0, self.array.shape, stride, False, {}),
            )

    storages: dict[str, bytes] = {}

    class _Pickler(pickle.Pickler):
        def persistent_id(self, obj):
            if isinstance(obj, tuple) and len(obj) == 3 and obj[0] == "storage":
                storages[obj[1]] = np.ascontiguousarray(obj[2], dtype=np.float32).tobytes()
                return ("storage", FloatStorage, obj[1], "cpu", obj[2].size)
            return None

    buffer = io.BytesIO()
    data = {k: _Tensor(str(i), v.astype(np.float32)) for i, (k, v) in enumerate(tensors.items())}
    _Pickler(buffer, protocol=2).dump(data)
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as archive:
        archive.writestr("archive/data.pkl", buffer.getvalue())
        for key, raw in storages.items():
            archive.writestr(f"archive/data/{key}", raw)
    return out.getvalue()


def test_landmark_reader_without_torch(monkeypatch, tmp_path):
    """Fails if the reader reorders columns, drops rows or accepts other classes."""
    rng = np.random.default_rng(3)
    tensors = {"54": rng.uniform(0, 200, (100, 6)), "114": rng.uniform(0, 200, (100, 6))}
    payload = _torch_like_file(monkeypatch, tensors)
    path = tmp_path / lu.LANDMARK_FILE
    path.write_bytes(payload)
    got = lu.read_landmarks(path)
    assert set(got) == {"54", "114"}
    for key, value in tensors.items():
        np.testing.assert_allclose(got[key], value.astype(np.float32), rtol=0, atol=0)

    bad = io.BytesIO()
    with zipfile.ZipFile(bad, "w") as archive:
        archive.writestr("archive/data.pkl", pickle.dumps(zipfile.ZipFile, protocol=2))
    with pytest.raises(pickle.UnpicklingError, match="refusing"):
        lu.read_torch_tensors(bad.getvalue())


def _landmarks_with(distances: np.ndarray, keys: list[str]) -> dict[str, np.ndarray]:
    out = {}
    for key, chunk in zip(keys, np.array_split(distances, len(keys)), strict=True):
        start = np.full((chunk.size, 3), 50.0)
        out[key] = np.hstack([start, start + np.c_[chunk, np.zeros((chunk.size, 2))]])
    return out


def test_loader_check_passes_and_fails(monkeypatch):
    """Fails if a wrong scale, a missing pair or an extra pair passes the loader check."""
    distances = np.random.default_rng(5).gamma(4.0, 3.5, size=1700)
    stats = (distances.mean(), *np.quantile(distances, [0.25, 0.5, 0.75]))
    monkeypatch.setattr(lu, "PAPER_INITIAL_MM", tuple(float(v) for v in stats))
    keys = ["2", "8", *(str(int(c)) for c in lu.CASES)]
    good = lu.loader_check(_landmarks_with(distances, keys))
    assert good["passed"] and good["largest_difference_mm"] < 1e-9
    assert not lu.loader_check(_landmarks_with(distances * 1.02, keys))["passed"]
    missing = lu.loader_check(_landmarks_with(distances, [*keys[:-1], "113"]))
    assert missing["missing_test_pairs"] == ["123"] and not missing["passed"]
    assert not lu.loader_check(_landmarks_with(distances, [*keys, "124"]))["passed"]
    # The ten COPDgene test pairs in the same file are left out of the pooling.
    extra = _landmarks_with(np.full(3000, 99.0), [str(k) for k in range(104, 114)])
    both = lu.loader_check({**_landmarks_with(distances, keys), **extra})
    assert both["passed"] and both["pairs_in_file"] == 17


def test_paper_values_are_the_supplement_row():
    """Fails if the reference numbers drift from supplement Table 3, "initial"."""
    assert lu.PAPER_INITIAL_MM == (14.02, 8.18, 12.21, 18.07)
    assert lu.LOADER_TOLERANCE_MM == 0.1


def test_affine_stage_keeps_offset_and_mask_is_used(tmp_path):
    """Fails if an affine stage recentres the images (cancelling the offset) or a
    composed two-stage transform loses the translation."""
    pytest.importorskip("itk")
    from scipy.ndimage import gaussian_filter, shift

    rng = np.random.default_rng(0)
    base = gaussian_filter(rng.normal(size=(40, 48, 56)), 3.0)
    base = 100.0 * base / base.std()
    s = np.array([3.0, -2.0, 1.0])
    moving = shift(base, shift=(s[2] / 2, s[1] / 2, s[0] / 2), order=3, mode="nearest")
    common = """(FixedInternalImagePixelType "float")
(MovingInternalImagePixelType "float")
(FixedImageDimension 3)
(MovingImageDimension 3)
(Registration "MultiResolutionRegistration")
(FixedImagePyramid "FixedSmoothingImagePyramid")
(MovingImagePyramid "MovingSmoothingImagePyramid")
(Interpolator "BSplineInterpolator")
(Metric "AdvancedNormalizedCorrelation")
(Optimizer "AdaptiveStochasticGradientDescent")
(ResampleInterpolator "FinalBSplineInterpolator")
(Resampler "DefaultResampler")
(NumberOfResolutions 2)
(MaximumNumberOfIterations 200)
(AutomaticParameterEstimation "true")
(ImageSampler "RandomCoordinate")
(NumberOfSpatialSamples 2000)
(NewSamplesEveryIteration "true")
(HowToCombineTransforms "Compose")
(DefaultPixelValue 0)
"""
    affine = tmp_path / "affine.txt"
    affine.write_text(
        common
        + '(Transform "AffineTransform")\n(AutomaticScalesEstimation "true")\n'
        + '(AutomaticTransformInitialization "true")\n',
        encoding="utf-8",
    )
    bspline = tmp_path / "bspline.txt"
    bspline.write_text(
        common + '(Transform "BSplineTransform")\n(FinalGridSpacingInPhysicalUnits 16 16 16)\n',
        encoding="utf-8",
    )
    mask = np.zeros(base.shape, dtype=np.uint8)
    mask[6:34, 8:40, 8:48] = 1
    for offset in ([0.0, 0.0, 0.0], [1.5, -1.0, 0.7]):
        field = eb.register_member(
            base,
            moving,
            spacing=(2.0, 2.0, 2.0),
            parameter_file=[affine, bspline],
            offset_xyz=np.array(offset),
            random_seed=1,
            fixed_mask_zyx=mask,
        )
        centre = np.median(field[:, 10:30, 12:36, 14:42].reshape(3, -1), axis=1)
        np.testing.assert_allclose(centre, s, atol=0.2)
    with pytest.raises(ValueError, match="mask"):
        eb.register_member(
            base,
            moving,
            spacing=(2.0, 2.0, 2.0),
            parameter_file=[bspline],
            offset_xyz=np.zeros(3),
            random_seed=1,
            fixed_mask_zyx=np.zeros_like(mask),
        )


def test_masks_follow_direction(monkeypatch, tmp_path):
    """Fails if reverse registration uses the fixed lung mask, or no mask is used."""
    sitk = pytest.importorskip("SimpleITK")
    script = _load_script("open_lung_elastix_case")
    shape_zyx = (14, 16, 18)
    blob = np.zeros(shape_zyx, dtype=np.float32)
    blob[4:10, 5:11, 6:12] = 1000.0

    def image(array):
        img = sitk.GetImageFromArray(array)
        img.SetSpacing((2.0, 2.0, 2.0))
        return img

    fixed_mask = np.zeros(shape_zyx, dtype=np.uint8)
    fixed_mask[2:12, 2:14, 2:8] = 1
    moving_mask = np.zeros(shape_zyx, dtype=np.uint8)
    moving_mask[2:12, 2:14, 9:16] = 1
    points = np.array([[12.0, 14.0, 12.0], [14.0, 16.0, 14.0], [16.0, 12.0, 10.0], [18, 18, 12]])
    payload = {
        "fixed": image(blob),
        "moving": image(blob),
        "fixed_mask": image(fixed_mask),
        "moving_mask": image(moving_mask),
        "fixed_points": {"primary": points},
        "moving_points": {"primary": points},
        "prealignment": "identity",
        "files_sha256": {"synthetic": "0"},
    }
    monkeypatch.setattr(script.RUNNER, "load_case", lambda cohort, case, workdir: payload)
    monkeypatch.setattr(eb, "fetch_breathhold_files", lambda d, attempts=4: [tmp_path / "a"])
    seen = []

    def fake(fixed, moving, *, spacing, parameter_file, offset_xyz, random_seed, **kw):
        seen.append(kw["fixed_mask_zyx"].copy())
        return np.zeros((3, *fixed.shape))

    monkeypatch.setattr(eb, "register_member", fake)
    for direction in ("forward", "reverse"):
        meta = script.register("lung250", "054", direction, tmp_path / "f", tmp_path / "w", None)
        assert meta["complete"] and meta["fixed_mask"]
        assert meta["name"].startswith("elastix_Par0011")
    forward, reverse = seen[0], seen[-1]
    assert len(seen) == 18
    assert forward[7, 8, 4] == 1 and forward[7, 8, 12] == 0
    assert reverse[7, 8, 12] == 1 and reverse[7, 8, 4] == 0


def test_landmarks_refused_before_merge(monkeypatch, tmp_path):
    """Fails if the landmark file could be fetched from an unmerged checkout."""
    study = _load_script("lung250_study")

    class _Done:
        def __init__(self, code=0, out=""):
            self.returncode, self.stdout = code, out

    def fake_git(*args):
        if args[0] == "merge-base":
            return _Done(1)
        return _Done(0, "abc\n" if args[0] == "rev-parse" else "")

    monkeypatch.setattr(study, "_git", fake_git)
    monkeypatch.setattr(lu, "download_landmarks", lambda path: pytest.fail("downloaded"))
    with pytest.raises(SystemExit, match="not on origin/main"):
        study.landmarks(tmp_path)


def test_hypotheses_read_interval_lower_bound():
    """Fails if H1 or H2 pass on an interval that touches zero."""
    study = _load_script("lung250_study")
    result = {
        "combined_minus_spread": {"median_difference_95": [0.01, 0.2]},
        "combined_minus_ice": {"median_difference_95": [0.0, 0.2]},
    }
    assert study.hypotheses(result) == {"H1_combined_vs_spread": True, "H2_combined_vs_ice": False}


def test_near_1mm_headers_are_read_as_the_1mm_grid(monkeypatch, tmp_path):
    """Fails if a L2R-LungCT header (spacing 0.998 to 1.0016 mm) is refused or kept."""
    sitk = pytest.importorskip("SimpleITK")
    spacing = {"image": (0.998272, 1.00163, 0.996894), "mask": (1.001478, 1.000359, 1.0)}
    for name in lu.image_names("054"):
        array = np.zeros((6, 7, 8), dtype=np.float32 if "images" in name else np.uint8)
        img = sitk.GetImageFromArray(array)
        img.SetSpacing(spacing["image" if "images" in name else "mask"])
        img.SetOrigin((-150.0, -120.0, -300.0))
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        sitk.WriteImage(img, str(tmp_path / name))
    points = {"54": np.ones((3, 6))}
    case = lu.load_case("054", tmp_path, points)
    for key in ("fixed", "moving", "fixed_mask", "moving_mask"):
        assert case[key].GetSpacing() == (1.0, 1.0, 1.0)
        assert case[key].GetOrigin() == (0.0, 0.0, 0.0)
    far = sitk.GetImageFromArray(np.zeros((6, 7, 8), dtype=np.float32))
    far.SetSpacing((1.02, 1.0, 1.0))
    sitk.WriteImage(far, str(tmp_path / lu.image_names("054")[0]))
    with pytest.raises(ValueError, match="not 1 mm"):
        lu.load_case("054", tmp_path, points)
