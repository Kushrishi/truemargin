"""Check our Ruggieri sigma_h reimplementation against their released code.

Protocol: ``docs/ruggieri_code_check_protocol.md``. Our side of the check; their side
is ``ruggieri_code_check_theirs.py``, run in its own environment.

    # per case (our environment): write identical inputs and our map
    python scripts/ruggieri_code_check.py inputs --cohort ldq --case case3 \\
        --fields fields/ --record results/open_lung_elastix/cases/ldq_case3.json \\
        --out work/ --workdir prep/
    # per case, after their side ran: compare maps and landmark values
    python scripts/ruggieri_code_check.py case --inputs work/ldq_case3_inputs.npz \\
        --theirs work/ldq_case3_theirs.npz --out checks/
    # once: calibration inputs for their side, then the summary
    python scripts/ruggieri_code_check.py export-calibration --out calibration_inputs.npz
    python scripts/ruggieri_code_check.py summary --checks checks/ \\
        --calibration-theirs calibration_theirs.json --out results/ruggieri_code_check/
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import comparators, open_lung
from truemargin import ruggieri_sigma as rs

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ORIGINAL = ROOT / "results" / "ruggieri_head_to_head"
RECORDS = {
    "ldq": ROOT / "results" / "open_lung_elastix" / "cases",
    "popi": ROOT / "results" / "open_lung_elastix" / "cases",
    "abd": ROOT / "results" / "abdomen_liver_elastix" / "cases",
    "liv": ROOT / "results" / "abdomen_liver_elastix" / "cases",
}
MATCH_TOLERANCE = 1e-3  # sigma_h is unitless in [0, 1]
MATERIAL = 0.01
MIN_SPEARMAN = 0.99
CALIBRATION_TOLERANCE = 1e-6
MAX_FAILED_SHARE = 0.10


def _h2h() -> Any:
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "ruggieri_head_to_head", SCRIPTS / "ruggieri_head_to_head.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["ruggieri_head_to_head"] = module
    spec.loader.exec_module(module)
    return module


def original_cases() -> list[tuple[str, str]]:
    """Every case the original head-to-head scored (a rule that ignores any value)."""
    out = []
    for path in sorted((ORIGINAL / "sigma_h").glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        out.append((record["cohort"], record["case"]))
    return out


def inputs(cohort: str, case: str, fields: Path, record_path: Path, out: Path, workdir: Path):
    """Identical inputs for both implementations, built as the original head-to-head did."""
    h2h = _h2h()
    elx = h2h._module("open_lung_elastix_case")
    prepared = elx.RUNNER.prepare_case(cohort, case, workdir)
    forward = elx._load_direction(fields, cohort, case, "forward")
    if not forward.complete:
        raise SystemExit(f"{cohort} {case}: no complete forward field")
    if forward.meta["files_sha256"] != prepared["record"]["files_sha256"]:
        raise SystemExit(f"{cohort} {case}: field was computed from different source files")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    grid, spacing = prepared["grid"], prepared["spacing"]
    fixed, moving = prepared["fixed_zyx"], prepared["moving_zyx"]
    spacing_zyx = np.asarray([float(v) for v in spacing[::-1]])
    dvf_zyx = forward.u_mean[::-1]
    body, body_m = rs.body_mask(fixed), rs.body_mask(moving)
    ours = rs.sigma_h(fixed, moving, dvf_zyx, body, body_m, tuple(spacing_zyx))
    loaded = prepared["loaded"]
    points: dict[str, np.ndarray] = {}
    for reading, fixed_source in loaded["fixed_points"].items():
        points_grid = open_lung.source_to_grid(fixed_source, grid)
        inside = open_lung.landmarks_inside(points_grid, grid)
        if int(inside.sum()) != len(record["readings"][reading]["values"]["error_mm"]):
            raise SystemExit(f"{cohort} {case} {reading}: landmarks do not match the record")
        points[reading] = points_grid[inside]
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"{cohort}_{case}_inputs.npz"
    np.savez_compressed(
        path,
        fixed=fixed,
        moving=moving,
        dvf_zyx=dvf_zyx,
        spacing_zyx=spacing_zyx,
        spacing_xyz=np.asarray(spacing, dtype=float),
        sigma_ours=ours,
        body_ours=body,
        body_moving_ours=body_m,
        readings=np.asarray(sorted(points)),
        **{f"points|{k}": v for k, v in points.items()},
        meta=json.dumps({"cohort": cohort, "case": case}),
    )
    return path


def map_metrics(ours: np.ndarray, theirs: np.ndarray, body: np.ndarray) -> dict[str, Any]:
    inside = np.abs(ours[body] - theirs[body])
    outside = np.abs(ours[~body] - theirs[~body]) if (~body).any() else np.zeros(1)
    return {
        "max_abs_difference_in_body": float(inside.max()) if inside.size else 0.0,
        "p99_abs_difference_in_body": float(np.quantile(inside, 0.99)) if inside.size else 0.0,
        "max_abs_difference_outside_body": float(outside.max()),
    }


def landmark_metrics(ours: np.ndarray, theirs: np.ndarray) -> dict[str, Any]:
    from scipy.stats import spearmanr

    gap = np.abs(ours - theirs)
    rho = None
    if len(ours) >= 3 and np.ptp(ours) > 0 and np.ptp(theirs) > 0:
        rho = float(spearmanr(ours, theirs).statistic)
    return {"max_abs_difference": float(gap.max()), "spearman_ours_theirs": rho}


def case_check(inputs_path: Path, theirs_path: Path, out: Path) -> dict[str, Any]:
    data, theirs = np.load(inputs_path), np.load(theirs_path)
    meta = json.loads(str(data["meta"]))
    body_ours = data["body_ours"]
    result: dict[str, Any] = {
        **meta,
        "fixed_body_masks_identical": bool(np.array_equal(body_ours, theirs["body"])),
        "moving_body_masks_identical": bool(
            np.array_equal(data["body_moving_ours"], theirs["body_moving"])
        ),
        "map": map_metrics(data["sigma_ours"], theirs["sigma"].astype(np.float64), body_ours),
        "map_their_code_on_our_masks": map_metrics(
            data["sigma_ours"], theirs["sigma_on_our_masks"].astype(np.float64), body_ours
        ),
        "readings": {},
        "theirs_at_landmarks": {},
    }
    spacing = tuple(float(v) for v in data["spacing_xyz"])
    for reading in [str(r) for r in data["readings"]]:
        pts = data[f"points|{reading}"]
        ours_v = comparators.sample_scalar_physical(data["sigma_ours"], pts, spacing)
        theirs_v = comparators.sample_scalar_physical(
            theirs["sigma"].astype(np.float64), pts, spacing
        )
        result["readings"][reading] = landmark_metrics(np.asarray(ours_v), np.asarray(theirs_v))
        result["theirs_at_landmarks"][reading] = [round(float(v), 6) for v in theirs_v]
        saved = json.loads(
            (ORIGINAL / "sigma_h" / f"{meta['cohort']}_{meta['case']}.json").read_text()
        )["sigma_h"].get(reading)
        result["readings"][reading]["ours_vs_original_run_max_gap"] = (
            None
            if saved is None or len(saved) != len(ours_v)
            else float(np.max(np.abs(np.asarray(saved) - np.asarray(ours_v))))
        )
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{meta['cohort']}_{meta['case']}.json").write_text(
        json.dumps(result, sort_keys=True) + "\n", encoding="utf-8"
    )
    return result


def case_grade(check: dict[str, Any]) -> str:
    """matches / small_differences / material for one case (protocol, Outcomes)."""
    masks = check["fixed_body_masks_identical"] and check["moving_body_masks_identical"]
    lm = check["readings"].values()
    worst = max([v["max_abs_difference"] for v in lm] + [0.0])
    rhos = [v["spearman_ours_theirs"] for v in lm if v["spearman_ours_theirs"] is not None]
    if (
        masks
        and check["map"]["max_abs_difference_in_body"] <= MATCH_TOLERANCE
        and (worst <= MATCH_TOLERANCE)
    ):
        return "matches"
    if worst <= MATERIAL and all(r >= MIN_SPEARMAN for r in rhos):
        return "small_differences"
    return "material"


def _blocks() -> dict[str, dict[str, Any]]:
    """Every cohort/reading/regime block the original comparison scored, as case arrays."""
    h2h = _h2h()
    blocks: dict[str, dict[str, Any]] = {}
    for cohort, folder in RECORDS.items():
        pairs = []
        for path in sorted((ORIGINAL / "sigma_h").glob(f"{cohort}_*.json")):
            rec = folder / path.name
            if rec.exists():
                pairs.append((json.loads(rec.read_text()), json.loads(path.read_text())))
        pairs.sort(key=lambda p: int("".join(ch for ch in p[0]["case"] if ch.isdigit()) or 0))
        readings = sorted({k for r, _ in pairs for k in r.get("readings", {})})
        for reading in readings:
            for label, conv in (("convergence_regime", True), ("all_landmarks", False)):
                cases = [
                    c
                    for c in (h2h._case_arrays(r, s, reading, conv) for r, s in pairs)
                    if c is not None
                ]
                if len(cases) >= 5:
                    blocks[f"{cohort}/{reading}/{label}"] = {"cases": cases}
    return blocks


def export_calibration(out: Path) -> Path:
    blocks = _blocks()
    arrays: dict[str, np.ndarray] = {}
    index = {}
    for key, block in blocks.items():
        cases = block["cases"]
        index[key] = {"cases": len(cases), "arms": list(_h2h().ARMS)}
        for i, c in enumerate(cases):
            arrays[f"{key}|tre|{i}"] = c["tre"]
            for arm in index[key]["arms"]:
                arrays[f"{key}|{arm}|{i}"] = c[arm]
    out.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(out, index=json.dumps(index), **arrays)
    return out


def calibration_check(theirs: dict[str, Any], only: str | None = None) -> dict[str, Any]:
    """Our fold partition, scalars and pooled LECE against theirs on identical arrays.

    ``only`` keeps the blocks whose key starts with it (used by the tests)."""
    h2h = _h2h()
    blocks = {k: v for k, v in _blocks().items() if only is None or k.startswith(only)}
    out: dict[str, Any] = {"blocks": {}, "matches": True}
    for key, block in blocks.items():
        cases = block["cases"]
        n = len(cases)
        ours_folds = [sorted(int(i) for i in t) for t in rs.kfold_splits(n)]
        entry: dict[str, Any] = {"folds_identical": ours_folds == theirs[key]["folds"]}
        tre = np.concatenate([c["tre"] for c in cases])
        for arm in h2h.ARMS:
            scalars = []
            for test in rs.kfold_splits(n):
                train = [i for i in range(n) if i not in set(test)]
                scalars.append(
                    rs.fit_c_grid(
                        np.concatenate([cases[i]["tre"] for i in train]),
                        np.concatenate([cases[i][arm] for i in train]),
                    )
                )
            oof = h2h._oof(cases, arm)
            lece = rs.compute_lece(tre, np.concatenate(oof))
            t = theirs[key]["arms"][arm]
            entry[arm] = {
                "max_scalar_gap": float(np.max(np.abs(np.subtract(scalars, t["fold_scalars"])))),
                "lece_gap_mm": abs(lece - t["lece_pooled_out_of_fold_mm"]),
            }
            if (
                entry[arm]["max_scalar_gap"] > CALIBRATION_TOLERANCE
                or entry[arm]["lece_gap_mm"] > CALIBRATION_TOLERANCE
            ):
                out["matches"] = False
        if not entry["folds_identical"]:
            out["matches"] = False
        out["blocks"][key] = entry
    return out


def summary(checks: Path, calibration_theirs: Path, out: Path) -> dict[str, Any]:
    out.mkdir(parents=True, exist_ok=True)
    if (out / "summary.json").exists():
        raise SystemExit("summary exists; a frozen check is never overwritten")
    planned = original_cases()
    found = {}
    for cohort, case in planned:
        path = checks / f"{cohort}_{case}.json"
        if path.exists():
            found[(cohort, case)] = json.loads(path.read_text(encoding="utf-8"))
    grades = {f"{c}_{k}": case_grade(v) for (c, k), v in found.items()}
    failed = sorted(f"{c}_{k}" for c, k in planned if (c, k) not in found)
    calib = calibration_check(json.loads(calibration_theirs.read_text(encoding="utf-8")))
    if len(failed) > MAX_FAILED_SHARE * len(planned):
        outcome = "not_established"
    elif "material" in grades.values():
        outcome = "materially_different"
    elif "small_differences" in grades.values() or not calib["matches"]:
        outcome = "small_differences"
    else:
        outcome = "matches"
    result = {
        "protocol": "docs/ruggieri_code_check_protocol.md",
        "their_code": "github.com/ruruggi/dir-uncertainty v1.0.0 (796f2f6d)",
        "cases_planned": len(planned),
        "cases_checked": len(found),
        "cases_without_a_check": failed,
        "case_grades": grades,
        "largest_landmark_difference": max(
            (v["max_abs_difference"] for f in found.values() for v in f["readings"].values()),
            default=None,
        ),
        "largest_map_difference_in_body": max(
            (f["map"]["max_abs_difference_in_body"] for f in found.values()), default=None
        ),
        "calibration": calib,
        "outcome": outcome,
        "rerun_with_their_values": outcome != "matches" and outcome != "not_established",
    }
    (out / "summary.json").write_text(
        json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    if result["rerun_with_their_values"]:
        their_sigma = out / "sigma_h_their_code"
        their_sigma.mkdir(exist_ok=True)
        for (cohort, case), check in found.items():
            original = json.loads((ORIGINAL / "sigma_h" / f"{cohort}_{case}.json").read_text())
            original["method"] = "Ruggieri et al. 2026 sigma_body_local (their code, v1.0.0)"
            original["sigma_h"] = check["theirs_at_landmarks"]
            (their_sigma / f"{cohort}_{case}.json").write_text(
                json.dumps(original, sort_keys=True) + "\n", encoding="utf-8"
            )
        h2h = _h2h()
        for cohort, folder in RECORDS.items():
            rerun = h2h.compare(folder, their_sigma, cohort, ["all"])
            (out / f"head_to_head_their_code_{cohort}.json").write_text(
                json.dumps(rerun, indent=1, sort_keys=True, allow_nan=False) + "\n"
            )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)
    i = sub.add_parser("inputs")
    i.add_argument("--cohort", required=True)
    i.add_argument("--case", required=True)
    i.add_argument("--fields", type=Path, required=True)
    i.add_argument("--record", type=Path, required=True)
    i.add_argument("--out", type=Path, required=True)
    i.add_argument("--workdir", type=Path, default=Path("ruggieri_work"))
    c = sub.add_parser("case")
    c.add_argument("--inputs", type=Path, required=True)
    c.add_argument("--theirs", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    e = sub.add_parser("export-calibration")
    e.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("summary")
    s.add_argument("--checks", type=Path, required=True)
    s.add_argument("--calibration-theirs", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    a = parser.parse_args(argv)
    if a.action == "inputs":
        a.workdir.mkdir(parents=True, exist_ok=True)
        inputs(a.cohort, a.case, a.fields, a.record, a.out, a.workdir)
    elif a.action == "case":
        case_check(a.inputs, a.theirs, a.out)
    elif a.action == "export-calibration":
        export_calibration(a.out)
    else:
        result = summary(a.checks, a.calibration_theirs, a.out)
        print(f"RUGGIERI_CODE_CHECK outcome={result['outcome']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
