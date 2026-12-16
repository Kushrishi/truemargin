"""Head-to-head with Ruggieri et al. (2026) on our own cases and registrations.

Protocol: ``docs/ruggieri_head_to_head_protocol.md``. Two steps::

    # per case, in Actions, from the saved elastix fields of the frozen studies
    python scripts/ruggieri_head_to_head.py sigma --cohort ldq --case case3 \\
        --fields fields/ --out sigma_h/ --workdir work/
    # once, on the per-case files and the existing case records
    python scripts/ruggieri_head_to_head.py compare \\
        --records results/open_lung_elastix/cases --cohort ldq \\
        --sigma results/ruggieri_head_to_head/sigma_h --out results/ruggieri_head_to_head/ldq.json

``sigma`` rebuilds the case exactly as the study's scoring step did, computes the
Ruggieri sigma_h map from the fixed and moving images and our forward mean field
(``truemargin.ruggieri_sigma``), and samples it at the same landmarks the case
record scored, in the same order. It also recomputes the landmark error and
refuses to write if it differs from the record by more than 1e-4 mm.
``compare`` calibrates every error bar the same way (one scalar, LECE-minimising,
5-fold over cases, seed 42) and reports out-of-fold LECE and ranking.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import comparators, open_lung
from truemargin import ruggieri_sigma as rs
from truemargin.scripting import require_records

SCRIPTS = Path(__file__).resolve().parent
CONVERGENCE_MM = 10.0
BOOTSTRAP = 2000
SEED = 20261216
ARMS = ("sigma_h", "spread", "ice", "constant")


def _module(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def sigma(
    cohort: str, case: str, fields: Path, record_path: Path, out: Path, workdir: Path
) -> dict:
    elx = _module("open_lung_elastix_case")
    prepared = elx.RUNNER.prepare_case(cohort, case, workdir)
    forward = elx._load_direction(fields, cohort, case, "forward")
    if not forward.complete:
        raise SystemExit(f"{cohort} {case}: no complete forward field")
    if forward.meta["files_sha256"] != prepared["record"]["files_sha256"]:
        raise SystemExit(f"{cohort} {case}: field was computed from different source files")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    grid, spacing = prepared["grid"], prepared["spacing"]
    fixed, moving = prepared["fixed_zyx"], prepared["moving_zyx"]
    spacing_zyx = tuple(float(v) for v in spacing[::-1])
    dvf_zyx = forward.u_mean[::-1]  # x/y/z components -> [dz, dy, dx]
    smap = rs.sigma_h(
        fixed, moving, dvf_zyx, rs.body_mask(fixed), rs.body_mask(moving), spacing_zyx
    )
    loaded = prepared["loaded"]
    readings = {}
    for reading, fixed_source in loaded["fixed_points"].items():
        points_grid = open_lung.source_to_grid(fixed_source, grid)
        inside = open_lung.landmarks_inside(points_grid, grid)
        kept = points_grid[inside]
        outcomes = open_lung.landmark_outcomes(
            u_mean=forward.u_mean,
            sigma=forward.sigma,
            fixed_points_grid=kept,
            moving_points_source=loaded["moving_points"][reading][inside],
            grid=grid,
            translation_xyz=prepared["translation"],
        )
        stored = np.array(
            [np.nan if v is None else v for v in record["readings"][reading]["values"]["error_mm"]]
        )
        gap = np.nanmax(np.abs(stored - outcomes["error_mm"]))
        if len(stored) != len(kept) or not gap < 1e-4:
            raise SystemExit(f"{cohort} {case} {reading}: landmarks do not match the record")
        values = comparators.sample_scalar_physical(smap, kept, spacing)
        readings[reading] = [round(float(v), 6) for v in values]
    result = {
        "cohort": cohort,
        "case": case,
        "method": "Ruggieri et al. 2026 sigma_body_local (reimplemented)",
        "body_voxels": int(rs.body_mask(fixed).sum()),
        "sigma_h": readings,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{cohort}_{case}.json").write_text(json.dumps(result, sort_keys=True) + "\n")
    return result


def _case_arrays(record: dict, sig: dict, reading: str, convergence: bool) -> dict | None:
    if (
        record.get("status") != "complete"
        or reading not in sig["sigma_h"]
        or reading not in record.get("readings", {})
    ):
        return None
    values = record["readings"][reading]["values"]

    def arr(key: str) -> np.ndarray:
        raw = values.get(key)
        return np.array([np.nan if v is None else v for v in raw], dtype=float)

    data = {
        "tre": arr("error_mm"),
        "sigma_h": np.asarray(sig["sigma_h"][reading], dtype=float),
        "spread": arr("spread_mm"),
        "ice": arr("ice_mm") if values.get("ice_mm") is not None else None,
    }
    if data["ice"] is None:
        return None
    data["constant"] = np.ones_like(data["tre"])
    keep = np.all(np.isfinite(np.stack([data[k] for k in ("tre", *ARMS)])), axis=0)
    if convergence:
        keep &= data["tre"] <= CONVERGENCE_MM
    if keep.sum() < 3:
        return None
    return {k: v[keep] for k, v in data.items()}


def _oof(cases: list[dict], arm: str) -> list[np.ndarray]:
    """Out-of-fold calibrated sigma per case (one scalar fitted on the other folds)."""
    out: list[np.ndarray] = [np.empty(0)] * len(cases)
    for test in rs.kfold_splits(len(cases)):
        train = [i for i in range(len(cases)) if i not in set(test)]
        tre = np.concatenate([cases[i]["tre"] for i in train])
        raw = np.concatenate([cases[i][arm] for i in train])
        c = rs.fit_c_grid(tre, raw)
        for i in test:
            out[i] = c * cases[i][arm]
    return out


def _rank_metrics(cases: list[dict], arm: str) -> dict:
    from scipy.stats import spearmanr

    rhos = []
    for d in cases:
        if arm == "constant" or np.ptp(d[arm]) == 0:
            continue
        rho = spearmanr(d[arm], d["tre"]).statistic
        if np.isfinite(rho):
            rhos.append(float(rho))
    return {"median_within_case_rho": float(np.median(rhos)) if rhos else None}


def compare_cohort(cases: list[dict]) -> dict:
    tre = np.concatenate([d["tre"] for d in cases])
    oof = {arm: _oof(cases, arm) for arm in ARMS}
    out: dict[str, Any] = {"cases": len(cases), "landmarks": int(len(tre)), "arms": {}}
    for arm in ARMS:
        pooled = rs.compute_lece(tre, np.concatenate(oof[arm]))
        folds = [
            rs.compute_lece(
                np.concatenate([cases[i]["tre"] for i in t]),
                np.concatenate([oof[arm][i] for i in t]),
            )
            for t in rs.kfold_splits(len(cases))
        ]
        out["arms"][arm] = {
            "lece_pooled_out_of_fold_mm": pooled,
            "lece_mean_of_test_folds_mm": float(np.mean(folds)),
            **_rank_metrics(cases, arm),
        }
    rng = np.random.default_rng(SEED)
    diffs = {"spread": [], "ice": []}
    for _ in range(BOOTSTRAP):
        pick = rng.integers(0, len(cases), len(cases))
        t = np.concatenate([cases[i]["tre"] for i in pick])
        base = rs.compute_lece(t, np.concatenate([oof["sigma_h"][i] for i in pick]))
        for arm in diffs:
            diffs[arm].append(
                rs.compute_lece(t, np.concatenate([oof[arm][i] for i in pick])) - base
            )
    out["difference_vs_sigma_h"] = {}
    for arm, vals in diffs.items():
        point = (
            out["arms"][arm]["lece_pooled_out_of_fold_mm"]
            - out["arms"]["sigma_h"]["lece_pooled_out_of_fold_mm"]
        )
        lo, hi = (float(np.percentile(vals, q)) for q in (2.5, 97.5))
        verdict = "lower_lece" if hi < 0 else ("higher_lece" if lo > 0 else "not_established")
        out["difference_vs_sigma_h"][arm] = {"point_mm": point, "ci": [lo, hi], "verdict": verdict}
    return out


def compare(records: Path, sigma_dir: Path, cohort: str, readings: list[str]) -> dict:
    result: dict[str, Any] = {
        "protocol": "docs/ruggieri_head_to_head_protocol.md",
        "calibration": "one scalar per arm, LECE-minimising grid, 5-fold over cases (seed 42)",
        "convergence_mm": CONVERGENCE_MM,
        "readings": {},
    }
    pairs = []
    for path in sorted(sigma_dir.glob(f"{cohort}_*.json")):
        sig = json.loads(path.read_text())
        rec_path = records / path.name
        if rec_path.exists():
            pairs.append((json.loads(rec_path.read_text()), sig))
    pairs.sort(key=lambda p: int("".join(ch for ch in p[0]["case"] if ch.isdigit()) or 0))
    if readings == ["all"]:
        readings = sorted({k for r, _ in pairs for k in r.get("readings", {})})
    for reading in readings:
        block = {}
        for label, conv in (("convergence_regime", True), ("all_landmarks", False)):
            cases = [
                c for c in (_case_arrays(r, s, reading, conv) for r, s in pairs) if c is not None
            ]
            block[label] = compare_cohort(cases) if len(cases) >= 5 else {"cases": len(cases)}
        result["readings"][reading] = block
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)
    s = sub.add_parser("sigma")
    s.add_argument("--cohort", required=True)
    s.add_argument("--case", required=True)
    s.add_argument("--fields", type=Path, required=True)
    s.add_argument("--record", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    s.add_argument("--workdir", type=Path, default=Path("ruggieri_work"))
    c = sub.add_parser("compare")
    c.add_argument("--records", type=Path, required=True)
    c.add_argument("--sigma", type=Path, required=True)
    c.add_argument("--cohort", required=True)
    c.add_argument("--readings", default="all")
    c.add_argument("--out", type=Path, required=True)
    a = parser.parse_args(argv)
    if a.action == "sigma":
        a.workdir.mkdir(parents=True, exist_ok=True)
        sigma(a.cohort, a.case, a.fields, a.record, a.out, a.workdir)
    else:
        require_records(a.records)
        require_records(a.sigma, f"{a.cohort}_*.json")
        result = compare(a.records, a.sigma, a.cohort, a.readings.split(","))
        a.out.parent.mkdir(parents=True, exist_ok=True)
        a.out.write_text(json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
