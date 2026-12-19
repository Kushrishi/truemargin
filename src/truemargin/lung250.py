"""Lung250M-4B validation pairs for the fresh combined-score test.

Protocol: ``docs/breathhold_elastix_protocol.md`` (Part 2). Falta et al.,
"Lung250M-4B: a combined 3D dataset for CT- and point cloud-based intra-patient
lung registration", NeurIPS 2023 Datasets and Benchmarks.

The 15 pairs are the validation pairs with manual landmarks and a CC-BY licence:
L2R-LungCT 054 to 056, TCIA-Ventilation 094 and 097 (inhale and exhale) and
TCIA-NLST 114 to 123 (follow-up scans). Images and lung masks come from the
dataset's public share. The landmark file comes from the dataset's repository at
a pinned commit and is read without PyTorch. Scan ``_1`` is fixed, ``_2`` moving,
as in the dataset's own evaluation. Images are 1 mm isotropic and landmarks are
voxel indices (x, y, z) of each scan, so an index is a millimetre position once
the image is placed at origin zero with identity direction.
"""

from __future__ import annotations

import hashlib
import io
import pickle
import time
import urllib.request
import zipfile
from collections import OrderedDict
from pathlib import Path
from typing import Any

import numpy as np

COHORT = "lung250"
INHALE_EXHALE = ("054", "055", "056", "094", "097")
FOLLOW_UP = tuple(f"{k:03d}" for k in range(114, 124))
CASES = INHALE_EXHALE + FOLLOW_UP
GROUPS = {"inhale_exhale": INHALE_EXHALE, "nlst_follow_up": FOLLOW_UP}

SHARE = "https://cloud.imi.uni-luebeck.de/public.php/webdav/"
SHARE_TOKEN = "s64fqbPpXNexBPP"  # public share token from the dataset README
REPO_COMMIT = "53598ca8f64b13aeb774bc6e6ace486f78d73688"
LANDMARK_URL = (
    "https://raw.githubusercontent.com/multimodallearning/Lung250M-4B/"
    f"{REPO_COMMIT}/evaluation/lms_validation.pth"
)
LANDMARK_FILE = "lms_validation.pth"
# Supplement Table 3, "initial" row: mean and 25/50/75% of the initial landmark
# distance in mm, pooled over all 17 validation pairs of the landmark file.
PAPER_INITIAL_MM = (14.02, 8.18, 12.21, 18.07)
LOADER_TOLERANCE_MM = 0.1
# The landmark file also holds the ten DIR-Lab COPDgene test pairs; the paper's
# validation row covers the other 17, so the loader check leaves these out.
COPD_TEST_PAIRS = range(104, 114)
# Header spacing accepted as 1 mm. The L2R-LungCT pairs' headers differ by up to
# 0.0037 mm (images) and 0.0015 mm (masks); the voxel grid is the 1 mm grid.
SPACING_TOLERANCE_MM = 0.01


def image_names(case: str) -> list[str]:
    return [f"{d}/case_{case}_{k}.nii.gz" for d in ("imagesTs", "masksTs") for k in (1, 2)]


def _get(url: str, headers: dict[str, str], attempts: int = 5) -> bytes:
    last: Exception | None = None
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310
                data = response.read()
                length = response.headers.get("Content-Length")
            if length is not None and int(length) != len(data):
                raise OSError(f"short read {len(data)} of {length}")
            return data
        except Exception as exc:  # pragma: no cover - network
            last = exc
            time.sleep(10 * (attempt + 1))
    raise RuntimeError(f"download failed: {url}: {last}")  # pragma: no cover - network


def download_images(root: Path) -> dict[str, str]:
    """Fetch the 60 image and mask files of the 15 pairs; returns SHA-256 by name."""
    import base64

    auth = "Basic " + base64.b64encode(f"{SHARE_TOKEN}:".encode()).decode()
    headers = {"Authorization": auth, "X-Requested-With": "XMLHttpRequest"}
    hashes: dict[str, str] = {}
    for case in CASES:
        for name in image_names(case):
            path = root / name
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                part = path.with_suffix(".part")
                part.write_bytes(_get(SHARE + name, headers))
                part.rename(path)
            hashes[name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def download_landmarks(path: Path) -> str:
    """Fetch the landmark file once; returns its SHA-256. Run only after merge."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(_get(LANDMARK_URL, {}))
    return hashlib.sha256(path.read_bytes()).hexdigest()


_DTYPES = {
    "FloatStorage": np.float32,
    "DoubleStorage": np.float64,
    "HalfStorage": np.float16,
    "LongStorage": np.int64,
    "IntStorage": np.int32,
    "ShortStorage": np.int16,
}


def read_torch_tensors(payload: bytes) -> Any:
    """Read a ``torch.save`` zip file of plain tensors without importing torch.

    Only dense tensors, dicts and lists are accepted; any other class raises.
    """

    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        names = archive.namelist()
        pickles = [n for n in names if n.endswith("/data.pkl")]
        if len(pickles) != 1:
            raise ValueError("not a torch zip file with one data.pkl")
        prefix = pickles[0][: -len("data.pkl")]

        def rebuild(storage, offset, size, stride, *_rest):
            itemsize = storage.itemsize
            return np.lib.stride_tricks.as_strided(
                storage[offset:],
                shape=tuple(size),
                strides=tuple(s * itemsize for s in stride),
            ).copy()

        class _Reader(pickle.Unpickler):
            def find_class(self, module: str, name: str) -> Any:
                if module == "torch._utils" and name == "_rebuild_tensor_v2":
                    return rebuild
                if module == "torch" and name in _DTYPES:
                    return name
                if module == "collections" and name == "OrderedDict":
                    return OrderedDict
                raise pickle.UnpicklingError(f"refusing {module}.{name}")

            def persistent_load(self, pid: Any) -> np.ndarray:
                kind, storage_type, key, _location, _numel = pid
                if kind != "storage" or storage_type not in _DTYPES:
                    raise pickle.UnpicklingError(f"unsupported storage {pid!r}")
                raw = archive.read(f"{prefix}data/{key}")
                return np.frombuffer(raw, dtype=_DTYPES[storage_type])

        return _Reader(io.BytesIO(archive.read(pickles[0]))).load()


def read_landmarks(path: Path) -> dict[str, np.ndarray]:
    """Case number (no leading zeros, as in the file) -> (n, 6) fixed xyz, moving xyz."""
    data = read_torch_tensors(path.read_bytes())
    out = {str(k): np.asarray(v, dtype=np.float64) for k, v in dict(data).items()}
    for key, value in out.items():
        if value.ndim != 2 or value.shape[1] != 6 or not np.isfinite(value).all():
            raise ValueError(f"landmarks of case {key} have shape {value.shape}")
    return out


def loader_check(landmarks: dict[str, np.ndarray]) -> dict[str, Any]:
    """Pooled initial distances against the paper's validation row; stops on mismatch."""
    landmarks = {k: v for k, v in landmarks.items() if int(k) not in COPD_TEST_PAIRS}
    distances = np.concatenate(
        [np.linalg.norm(v[:, :3] - v[:, 3:], axis=1) for v in landmarks.values()]
    )
    ours = (float(distances.mean()), *(float(q) for q in np.quantile(distances, [0.25, 0.5, 0.75])))
    worst = max(abs(a - b) for a, b in zip(ours, PAPER_INITIAL_MM, strict=True))
    missing = [c for c in CASES if str(int(c)) not in landmarks]
    result = {
        "pairs_in_file": len(landmarks),
        "landmarks": int(distances.size),
        "ours_mean_q25_q50_q75_mm": [round(v, 4) for v in ours],
        "paper_mean_q25_q50_q75_mm": list(PAPER_INITIAL_MM),
        "largest_difference_mm": round(worst, 4),
        "missing_test_pairs": missing,
        "passed": bool(worst <= LOADER_TOLERANCE_MM and not missing and len(landmarks) == 17),
    }
    return result


def load_case(case: str, root: Path, landmarks: dict[str, np.ndarray]) -> dict[str, Any]:
    """Loader in the shape ``open_lung_run_case.prepare_case`` expects, with lung masks."""
    import SimpleITK as sitk

    if case not in CASES:
        raise ValueError(f"case {case!r} is not in the frozen Lung250M-4B test set")
    files: dict[str, str] = {}
    images: dict[str, Any] = {}
    for name in image_names(case):
        path = root / name
        files[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        image = sitk.ReadImage(str(path))
        if not np.allclose(image.GetSpacing(), (1.0, 1.0, 1.0), atol=SPACING_TOLERANCE_MM):
            raise ValueError(f"{name} is not 1 mm isotropic: {image.GetSpacing()}")
        # The dataset's landmarks and its own evaluation are in voxel units; the
        # L2R-LungCT headers (054 to 056) differ from 1 mm by up to 0.004 mm.
        image.SetSpacing((1.0, 1.0, 1.0))
        image.SetOrigin((0.0, 0.0, 0.0))
        image.SetDirection((1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0))
        images[name] = image
    fixed, moving, fixed_mask, moving_mask = (images[n] for n in image_names(case))
    if fixed.GetSize() != fixed_mask.GetSize() or moving.GetSize() != moving_mask.GetSize():
        raise ValueError("image and mask sizes differ")
    points = landmarks[str(int(case))]
    return {
        "fixed": fixed,
        "moving": moving,
        "fixed_mask": fixed_mask,
        "moving_mask": moving_mask,
        "fixed_points": {"primary": points[:, :3].copy()},
        "moving_points": {"primary": points[:, 3:].copy()},
        "prealignment": "geometric_centre_translation",
        "source_frames": {
            "fixed_scan": "_1",
            "moving_scan": "_2",
            "frame": "origin zero, identity direction, 1 mm voxels, landmark = voxel index",
        },
        "files_sha256": files,
    }
