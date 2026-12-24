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


def their_sigma(cc, runner, fixed, moving, dvf_zyx, spacing_zyx, body=None, body_moving=None):
    """Their sigma_body_local with their defaults, on CPU, float32 inputs as in their pipeline."""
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
    )
    return np.asarray(s.squeeze().cpu().numpy(), dtype=np.float64), b, bm


def sigma(repo: Path, inputs: Path, out: Path) -> None:
    cc, runner = _load(repo)
    data = np.load(inputs)
    spacing = tuple(float(v) for v in data["spacing_zyx"])
    own, body, body_m = their_sigma(
        cc, runner, data["fixed"], data["moving"], data["dvf_zyx"], spacing
    )
    # Diagnostic only: their map on our body masks, to tell a mask difference from a map one.
    on_ours, _, _ = their_sigma(
        cc,
        runner,
        data["fixed"],
        data["moving"],
        data["dvf_zyx"],
        spacing,
        data["body_ours"],
        data["body_moving_ours"],
    )
    np.savez_compressed(
        out,
        sigma=own.astype(np.float32),
        body=body,
        body_moving=body_m,
        sigma_on_our_masks=on_ours.astype(np.float32),
    )


def calibration(repo: Path, inputs: Path, out: Path) -> None:
    """Their fold partition, fitted scalar per fold and pooled out-of-fold LECE."""
    _load(repo)
    from sklearn.model_selection import KFold
    from validation.calibrate import fit_c_grid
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
            arms[arm] = {"fold_scalars": scalars, "lece_pooled_out_of_fold_mm": float(lece)}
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
    s, b, bm = their_sigma(cc, runner, fixed, moving, dvf, (2.0, 2.0, 2.0))
    assert s.shape == fixed.shape and np.isfinite(s).all() and b.any() and bm.any()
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
