"""Run Ruggieri et al.'s released code on inputs written by ``ruggieri_code_check.py``.

Runs in its own environment with their pinned dependencies and their repository
checked out at tag v1.0.0 (commit 796f2f6d). It imports nothing from TrueMargin, and
only numpy, json and argparse besides their code. Protocol:
``docs/ruggieri_code_check_protocol.md``.

    python ruggieri_code_check_theirs.py sigma --repo dir-uncertainty \\
        --inputs case_inputs.npz --out case_theirs.npz
    python ruggieri_code_check_theirs.py calibration --repo dir-uncertainty \\
        --inputs calibration_inputs.npz --out calibration_theirs.json
    python ruggieri_code_check_theirs.py synthetic --repo dir-uncertainty --out synthetic.npz
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import types
from pathlib import Path

import numpy as np


def _load(repo: Path):
    """Import their modules the way their own scripts do (lib/ and lib/validation on the path)."""
    lib = str((repo / "lib").resolve())
    sys.path.insert(0, lib)
    sys.path.insert(0, lib + "/validation")
    sys.path.insert(0, str((repo / "scripts" / "C04_sigma_h").resolve()))
    if "validation" not in sys.modules:
        package = types.ModuleType("validation")
        package.__path__ = [lib + "/validation"]
        sys.modules["validation"] = package
    os.environ.setdefault("DIRUNC_DATASETS", "/nonexistent")
    import conventions_check as cc  # sigma_body_local
    import runner  # _estimate_body_mask
    import torch  # noqa: F401  (their code needs it)

    return cc, runner


def their_sigma(
    cc, runner, fixed, moving, dvf_zyx, spacing_zyx, body=None, body_moving=None, clip_r=None
):
    """Their sigma_body_local with their defaults, on CPU, float32 inputs as in their pipeline.

    ``clip_r`` stays None (their default, as their rebuild script calls it) except in the
    no-verdict diagnostic."""
    import torch

    fz = np.ascontiguousarray(fixed, dtype=np.float32)
    mz = np.ascontiguousarray(moving, dtype=np.float32)
    b = runner._estimate_body_mask(fz) if body is None else np.asarray(body, dtype=bool)
    bm = runner._estimate_body_mask(mz) if body_moving is None else np.asarray(body_moving, bool)
    s = cc.sigma_body_local(
        torch.from_numpy(fz),
        torch.from_numpy(mz),
        torch.from_numpy(np.ascontiguousarray(dvf_zyx, dtype=np.float32)),
        torch.from_numpy(np.ascontiguousarray(b)),
        torch.from_numpy(np.ascontiguousarray(bm)),
        tuple(float(v) for v in spacing_zyx),
        clip_r=clip_r,
    )
    return np.asarray(s.squeeze().cpu().numpy(), dtype=np.float64), b, bm


def convention_check(cc, fixed, moving, dvf_zyx, spacing_zyx, body) -> dict:
    """Their own check_warp on the same arrays, and its known-bad control (channels reversed)."""
    import torch

    f = torch.from_numpy(np.ascontiguousarray(fixed, dtype=np.float32))
    m = torch.from_numpy(np.ascontiguousarray(moving, dtype=np.float32))
    d = torch.from_numpy(np.ascontiguousarray(dvf_zyx, dtype=np.float32))
    b = torch.from_numpy(np.ascontiguousarray(body, dtype=bool))
    sp = tuple(float(v) for v in spacing_zyx)
    ok, ratio = cc.check_warp(f, m, cc.warp_zyx(m, d, sp), b)
    bad_ok, bad_ratio = cc.check_warp(
        f, m, cc.warp_zyx(m, d.flip(0).contiguous(), tuple(reversed(sp))), b
    )
    return {
        "check_warp_pass": bool(ok),
        "residual_ratio": float(ratio),
        "reversed_channels_pass": bool(bad_ok),
        "reversed_channels_ratio": float(bad_ratio),
    }


def landmark_values(lece_module, sigma_zyx: np.ndarray, voxels_xyz: np.ndarray) -> np.ndarray:
    """Their own landmark sampler (map in X, Y, Z order, voxel coordinates)."""
    return lece_module.predict_landmark_sigma(
        np.ascontiguousarray(sigma_zyx.transpose(2, 1, 0)), voxels_xyz
    )


def sigma(repo: Path, inputs: Path, out: Path) -> None:
    try:
        cc, runner = _load(repo)
        from validation import lece

        data = np.load(inputs)
        spacing = tuple(float(v) for v in data["spacing_zyx"])
        args = (data["fixed"], data["moving"], data["dvf_zyx"], spacing)
        own, body, body_m = their_sigma(cc, runner, *args)
        # Diagnostics only, no verdict: their map on our body masks (mask versus map),
        # and with the R clip at 0.99 that their rebuild script's notes mention.
        on_ours, _, _ = their_sigma(cc, runner, *args, data["body_ours"], data["body_moving_ours"])
        clipped, _, _ = their_sigma(cc, runner, *args, clip_r=0.99)
        sampled = {
            f"their_sampler|{r}": landmark_values(lece, own, data[f"voxels|{r}"])
            for r in [str(x) for x in data["readings"]]
        }
        np.savez_compressed(
            out,
            sigma=own.astype(np.float32),
            body=body,
            body_moving=body_m,
            sigma_on_our_masks=on_ours.astype(np.float32),
            sigma_clip_r_099=clipped.astype(np.float32),
            conventions=json.dumps(convention_check(cc, *args, body)),
            **sampled,
        )
    except Exception as exc:  # a crash on our inputs is itself a finding; record it
        np.savez_compressed(out, error=f"{type(exc).__name__}: {exc}")


def calibration(repo: Path, inputs: Path, out: Path) -> None:
    """Their fold partition, fitted scalar per fold and pooled out-of-fold LECE."""
    _load(repo)
    from sklearn.model_selection import KFold
    from validation.calibrate import CaseLandmarks, fit_c_grid, kfold_calibrate
    from validation.lece import compute_lece

    data = np.load(inputs)
    blocks = json.loads(str(data["index"]))
    result = {}
    for key, block in blocks.items():
        n = block["cases"]
        folds = [
            sorted(int(i) for i in test)
            for _, test in KFold(5, shuffle=True, random_state=42).split(list(range(n)))
        ]
        tre = [data[f"{key}|tre|{i}"] for i in range(n)]
        arms = {}
        for arm in block["arms"]:
            raw = [data[f"{key}|{arm}|{i}"] for i in range(n)]
            calibrated = [None] * n
            scalars = []
            for test in folds:
                train = [i for i in range(n) if i not in set(test)]
                c, _ = fit_c_grid(
                    np.concatenate([tre[i] for i in train]), np.concatenate([raw[i] for i in train])
                )
                scalars.append(float(c))
                for i in test:
                    calibrated[i] = c * raw[i]
            lece, _ = compute_lece(np.concatenate(tre), np.concatenate(calibrated))
            try:
                folds_direct = kfold_calibrate(
                    [CaseLandmarks(str(i), tre[i], raw[i]) for i in range(n)], n_splits=5, seed=42
                )
            except Exception as exc:  # reported, not hidden
                arms[arm] = {
                    "fold_scalars": scalars,
                    "lece_pooled_out_of_fold_mm": float(lece),
                    "kfold_calibrate_error": f"{type(exc).__name__}: {exc}",
                }
                continue
            arms[arm] = {
                "fold_scalars": scalars,
                "lece_pooled_out_of_fold_mm": float(lece),
                "kfold_calibrate_scalars": [float(f.c_grid) for f in folds_direct],
                "kfold_calibrate_test_lece_mm": [float(f.lece_test_grid) for f in folds_direct],
                "kfold_calibrate_test_cases": [
                    sorted(int(c) for c in f.test_cases) for f in folds_direct
                ],
            }
        result[key] = {"folds": folds, "arms": arms}
    out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n")


def synthetic(repo: Path, out: Path) -> None:
    """Code-path check on a made-up phantom (no case data): shape and finiteness only."""
    cc, runner = _load(repo)
    z, y, x = np.mgrid[:24, :28, :32].astype(np.float64)
    fixed = np.where(
        ((z - 12) / 9) ** 2 + ((y - 14) / 11) ** 2 + ((x - 16) / 13) ** 2 < 1,
        40.0 + 200.0 * np.sin(x / 3.0) * np.cos(y / 4.0),
        -1000.0,
    )
    moving = np.roll(fixed, 1, axis=2)
    dvf = np.stack([0.3 * np.sin(y / 5.0), 0.2 * np.cos(x / 6.0), np.full_like(x, 1.5)])
    from validation import lece

    s, b, bm = their_sigma(cc, runner, fixed, moving, dvf, (2.0, 2.0, 2.0))
    assert s.shape == fixed.shape and np.isfinite(s).all() and b.any() and bm.any()
    c, _, _ = their_sigma(cc, runner, fixed, moving, dvf, (2.0, 2.0, 2.0), clip_r=0.99)
    assert np.isfinite(c).all()
    conv = convention_check(cc, fixed, moving, dvf, (2.0, 2.0, 2.0), b)
    assert set(conv) == {
        "check_warp_pass",
        "residual_ratio",
        "reversed_channels_pass",
        "reversed_channels_ratio",
    }
    v = landmark_values(lece, s, np.array([[16.0, 14.0, 12.0], [10.5, 9.25, 8.0]]))
    assert v.shape == (2,) and np.isfinite(v).all()
    np.savez_compressed(out, fixed=fixed, moving=moving, dvf_zyx=dvf, sigma=s)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sigma", "calibration", "synthetic"))
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--inputs", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    a = parser.parse_args(argv)
    if a.action == "sigma":
        sigma(a.repo, a.inputs, a.out)
    elif a.action == "calibration":
        calibration(a.repo, a.inputs, a.out)
    else:
        synthetic(a.repo, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
