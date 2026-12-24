"""Development registrations and gates for docs/pancreas_contour_protocol.md (section 4).

Development patients only; test IDs are refused. Order of work (section 3): T and
the feasibility gate are already frozen (results/pancreas_contour/threshold.json,
feasibility.json). This script then

    register --candidate C   nine-member ensembles, forward only (CBCT fixed,
                             planning CT moving), one pair at a time
    score                    propagated-contour distances for rigid and each candidate
    gates                    choice by contour overlap, accuracy gate,
                             non-degeneracy gate, eligibility check

Candidates (section 4):
    elastix        Par0011 affine + B-spline stages, fixed mask = CBCT reconstruction
    elastix-voi    the same, fixed mask = reconstruction and VOI + 2 cm (needs a PTV)
    convexadam     convexAdam 0.2.0 MIND, package defaults, disp_hw 4 (48 mm), padding
                   outside the reconstruction masked, offset-and-resampling members

Safe to stop at any time: every member field is saved as it finishes, and a pair's
ensemble summary replaces them when all nine are done. Rerunning skips finished
work. A file named STOP in the work folder makes the runner exit after the
current member. elastix runs with 4 threads and its metric in one thread
(UseMultiThreadingForMetrics "false", as in the abdomen study on this machine).

    python scripts/pancreas_contour_dev.py register --candidate elastix --dev DEV --work W
    python scripts/pancreas_contour_dev.py score --dev DEV --work W
    python scripts/pancreas_contour_dev.py gates --work W --out dev_gates.json
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np
from scipy import ndimage

from truemargin import abdomen_convexadam as ac
from truemargin import comparators, ensemble
from truemargin import elastix_backbone as eb
from truemargin import pancreas_contour as pc

ROOT = Path(__file__).resolve().parents[1]
SPLIT = ROOT / "results/pancreas_contour/split.json"
THRESHOLD = ROOT / "results/pancreas_contour/threshold.json"
FEASIBILITY = ROOT / "results/pancreas_contour/feasibility.json"
CANDIDATES = ("elastix", "elastix-voi", "convexadam")
ORGANS = {
    "small_bowel": ("Bowel_sm_planCT", "Bowel_sm_CBCT", "Stomach_duo_CBCT"),
    "stomach_duodenum": ("Stomach_duo_planCT", "Stomach_duo_CBCT", "Bowel_sm_CBCT"),
}
CONVEXADAM_SETTING = ac.Setting(search=4, mask=True)  # mask = reconstruction only
SPACING = (pc.GRID_MM,) * 3


# --------------------------------------------------------------------- loading


def _dev_patients() -> set[str]:
    return set(json.loads(SPLIT.read_text())["development_patients"])


def _layout(patient_dir: Path) -> dict[str, Any]:
    """Planning CT, its RTSTRUCT, and the two resampled CBCTs with theirs."""
    import pydicom

    rts, images = [], {}
    for f in sorted(patient_dir.rglob("*.dcm")):
        ds = pydicom.dcmread(f, stop_before_pixels=True)
        if ds.Modality == "RTSTRUCT":
            ref = (
                ds.ReferencedFrameOfReferenceSequence[0]
                .RTReferencedStudySequence[0]
                .RTReferencedSeriesSequence[0]
                .SeriesInstanceUID
            )
            rts.append((f, {r.ROIName for r in ds.StructureSetROISequence}, ref))
        elif ds.Modality == "CT":
            images.setdefault(ds.SeriesInstanceUID, (f.parent, str(ds.get("SeriesDate", ""))))
    plan = [r for r in rts if "Bowel_sm_planCT" in r[1]]
    cbct = [r for r in rts if "Bowel_sm_CBCT" in r[1]]
    if len(plan) != 1 or len(cbct) != 2:
        raise RuntimeError(f"{patient_dir.name}: unexpected RTSTRUCT layout")
    pairs = sorted(((images[c[2]][1], images[c[2]][0], c[0]) for c in cbct), key=lambda x: x[0])
    return {
        "plan_dir": images[plan[0][2]][0],
        "plan_rt": plan[0][0],
        "cbcts": [
            {"date": d, "dir": i, "rt": r, "index": n + 1} for n, (d, i, r) in enumerate(pairs)
        ],
    }


def load_pair(patient_dir: Path, scan: int) -> dict[str, Any]:
    """Everything one pair needs, on the planning-CT grid cropped to the CBCT
    reconstruction, plus the 2 mm analysis grid."""
    lay = _layout(patient_dir)
    cb = lay["cbcts"][scan - 1]
    g_ct = pc.read_image_geometry(lay["plan_dir"])
    g_cb = pc.read_image_geometry(cb["dir"])
    if g_ct.shape != g_cb.shape or not np.allclose(g_ct.origin, g_cb.origin, atol=1e-3):
        raise RuntimeError(f"{patient_dir.name} CBCT {scan}: not on the planning grid")
    ct = pc.read_image_array(lay["plan_dir"])
    cbct = pc.read_image_array(cb["dir"])
    fov, _ = pc.reconstruction_mask(cbct)
    kk, jj, ii = np.nonzero(fov)
    sl = (
        slice(kk.min(), kk.max() + 1),
        slice(jj.min(), jj.max() + 1),
        slice(ii.min(), ii.max() + 1),
    )
    origin = g_ct.origin + np.array([ii.min(), jj.min(), kk.min()]) * g_ct.spacing
    crop = pc.Geometry(
        origin, g_ct.direction, g_ct.spacing, tuple(int(s.stop - s.start) for s in sl)
    )
    plan = {n: pc.rasterise(c, g_ct)[sl] for n, c in pc.read_rtstruct(lay["plan_rt"]).items()}
    manual = {n: pc.rasterise(c, g_cb)[sl] for n, c in pc.read_rtstruct(cb["rt"]).items()}
    grid = pc.make_grid(crop, np.ones(crop.shape, bool))
    fov_c = fov[sl]
    fixed = pc.resample_to_grid(np.where(fov_c, cbct[sl], np.nan), grid)
    fov_grid = np.isfinite(fixed)
    fixed = np.where(fov_grid, fixed, float(np.nanmin(fixed)))
    moving = pc.resample_to_grid(ct[sl], grid)
    moving = np.where(np.isfinite(moving), moving, float(np.nanmin(moving)))
    voi_grid = pc.resample_to_grid(plan["ROI"].astype(np.float32), grid) > 0.5
    return {
        "crop": crop,
        "grid": grid,
        "fixed": fixed.astype(np.float32),
        "moving": moving.astype(np.float32),
        "fov_ct": fov_c,
        "fov_grid": fov_grid,
        "voi_grid": voi_grid,
        "plan": plan,
        "manual": manual,
        "date": cb["date"],
    }


def _pairs(dev_root: Path) -> list[tuple[Path, int]]:
    dev = _dev_patients()
    out = []
    for p in sorted(d for d in dev_root.iterdir() if d.is_dir()):
        if p.name not in dev:
            raise SystemExit(f"refusing non-development patient {p.name}")
        out += [(p, 1), (p, 2)]
    return out


# ---------------------------------------------------------------- registering


def _single_thread_metric() -> None:
    import itk

    original = itk.elastix_registration_method

    def wrapped(fixed, moving, parameter_object=None, **kwargs):
        for stage in range(parameter_object.GetNumberOfParameterMaps()):
            parameter_object.SetParameter(stage, "UseMultiThreadingForMetrics", "false")
        return original(fixed, moving, parameter_object=parameter_object, **kwargs)

    itk.elastix_registration_method = wrapped


def _fixed_mask(pair: dict[str, Any], candidate: str) -> np.ndarray:
    mask = pair["fov_grid"].copy()
    if candidate == "elastix-voi":
        dist = ndimage.distance_transform_edt(~pair["voi_grid"], sampling=SPACING)
        mask &= dist <= pc.VOI_MASK_MARGIN_MM
    return mask


def _member(candidate: str, pair: dict[str, Any], k: int, work: Path) -> np.ndarray:
    fixed, moving = pair["fixed"], pair["moving"]
    if candidate.startswith("elastix"):
        stages = eb.fetch_breathhold_files(work / "parameters")
        return eb.register_member(
            fixed,
            moving,
            spacing=SPACING,
            parameter_file=stages,
            offset_xyz=eb.OFFSETS_MM[k],
            random_seed=eb.RANDOM_SEED_BASE + k,
            fixed_mask_zyx=_fixed_mask(pair, candidate),
        )
    import nibabel as nib

    method = _convexadam()
    folder = work / "masks"
    folder.mkdir(parents=True, exist_ok=True)
    paths = (folder / "fixed_mask.nii.gz", folder / "moving_mask.nii.gz")
    for path, m in zip(paths, (pair["fov_grid"], np.ones_like(pair["fov_grid"])), strict=True):
        nib.save(nib.Nifti1Image(ac.pad_to_multiple(m.astype(np.uint8)), np.eye(4)), path)
    shifted, moved = ac.member_image(moving, eb.OFFSETS_MM[k], SPACING, "offset")
    field = ac.register(method, fixed, shifted, SPACING, CONVEXADAM_SETTING, paths)
    return field - np.asarray(moved, dtype=np.float64).reshape(3, 1, 1, 1)


_CA: Any = None


def _convexadam() -> Any:
    global _CA
    if _CA is None:
        import torch
        from convexAdam.convex_adam_MIND import convex_adam_pt

        found = importlib.metadata.version("convexAdam")
        if found != ac.VERSION:
            raise SystemExit(f"convexAdam {found} is installed, the protocol fixes {ac.VERSION}")
        if not torch.cuda.is_available():
            raise SystemExit("ConvexAdam runs on the graphics card, and none is visible")
        torch.manual_seed(ac.SEED)
        _CA = convex_adam_pt
    return _CA


def register(candidate: str, dev_root: Path, work: Path) -> int:
    if candidate.startswith("elastix"):
        _single_thread_metric()
    for patient_dir, scan in _pairs(dev_root):
        out = work / candidate / f"{patient_dir.name}_cbct{scan}"
        if (out / "ensemble.npz").exists():
            continue
        out.mkdir(parents=True, exist_ok=True)
        pair = load_pair(patient_dir, scan)
        diagonal = float(np.linalg.norm(np.array(pair["fixed"].shape) * pc.GRID_MM))
        for k in range(eb.MEMBERS):
            if (work / "STOP").exists():
                print("STOP file found; exiting", flush=True)
                return 2
            mfile = out / f"member{k}.npy"
            if mfile.exists():
                continue
            t0 = time.time()
            try:
                field = _member(candidate, pair, k, work)
                reason = ensemble.validate_member_field(
                    field, expected_shape=(3, *pair["fixed"].shape), crop_diagonal_mm=diagonal
                )
            except Exception as exc:  # recorded, not retried
                if type(exc).__name__ == "OutOfMemoryError":
                    raise
                field, reason = None, f"registration_exception:{type(exc).__name__}:{exc}"
            if reason is None and field is not None:
                np.save(mfile, field.astype(np.float32))
            else:
                (out / f"member{k}.failed").write_text(str(reason))
            print(
                patient_dir.name,
                scan,
                candidate,
                k,
                reason or "ok",
                round(time.time() - t0),
                flush=True,
            )
        _summarise(out, candidate)
    return 0


def _summarise(out: Path, candidate: str) -> None:
    failed = sorted(out.glob("member*.failed"))
    record: dict[str, Any] = {
        "candidate": candidate,
        "failed_members": [f.read_text() for f in failed],
    }
    if not failed:
        fields = [np.load(out / f"member{k}.npy", mmap_mode="r") for k in range(eb.MEMBERS)]
        record["member_sha256"] = [
            hashlib.sha256(np.ascontiguousarray(f).tobytes()).hexdigest() for f in fields
        ]
        u_mean, sigma = ensemble.summarize_fields_blockwise(fields)
        np.savez_compressed(
            out / "ensemble.npz", u_mean=u_mean.astype(np.float32), sigma=sigma.astype(np.float32)
        )
        for k in range(eb.MEMBERS):
            (out / f"member{k}.npy").unlink()
    else:
        np.savez_compressed(out / "ensemble.npz", failed=np.array(True))
    (out / "ensemble.json").write_text(json.dumps(record, indent=1) + "\n")


# --------------------------------------------------------------------- scoring


def _organ_points(pair: dict[str, Any], organ: str, field: np.ndarray | None, t_mm: float):
    plan_name, manual_name, other_name = ORGANS[organ]
    s = pair["crop"].sampling
    maps = pc.pair_maps(
        pair["manual"][manual_name],
        pair["manual"][other_name],
        pair["plan"]["ROI"],
        pair["fov_ct"],
        s,
    )
    sdf = pc.signed_distance(pair["plan"][plan_name], s)
    pts = pc.propagated_points(sdf, pair["grid"], field)
    hi = (np.array(pair["grid"].shape[::-1]) - 1) * pc.GRID_MM
    pts = pts[np.all((pts >= 0) & (pts <= hi), axis=1)]
    return (
        pts,
        pc.score_points(pts, maps, pair["grid"], t_mm),
        pc.score_points(pts, maps, pair["grid"], t_mm, 1.5),
    )


def score(dev_root: Path, work: Path) -> int:
    t = json.loads(THRESHOLD.read_text())["T_mm"]
    for patient_dir, scan in _pairs(dev_root):
        name = f"{patient_dir.name}_cbct{scan}"
        target = work / "scores" / f"{name}.json"
        if target.exists():
            continue
        pair = load_pair(patient_dir, scan)
        rec: dict[str, Any] = {"pair": name, "date": pair["date"]}
        for method in ("rigid", *CANDIDATES):
            field = sigma = None
            if method != "rigid":
                f = work / method / name / "ensemble.npz"
                if not f.exists():
                    continue
                with np.load(f) as z:
                    if "failed" in z:
                        rec[method] = {"failed": True}
                        continue
                    field, sigma = z["u_mean"], z["sigma"]
            per: dict[str, Any] = {"failed": False}
            for organ in ORGANS:
                pts, s1, s15 = _organ_points(pair, organ, field, float(t[organ]))
                d = s1["distance_mm"][s1["scored"]]
                entry: dict[str, Any] = {
                    "scored_points": int(s1["scored"].sum()),
                    "sum_distance_mm": float(d.sum()),
                    "eligible": pc.stratum_eligible(s1["miss"], s1["scored"]),
                    "missed_points": int(s1["miss"].sum()),
                }
                if sigma is not None and s1["scored"].any():
                    spread = comparators.sample_scalar_physical(sigma, pts[s1["scored"]], SPACING)
                    q1, q3 = np.percentile(spread, [25, 75])
                    entry["spread_iqr_mm"] = float(q3 - q1)
                per[organ] = entry
            rec[method] = per
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(rec, indent=1) + "\n")
        print(name, json.dumps({m: rec[m] for m in rec if m not in ("pair", "date")}), flush=True)
    return 0


# ----------------------------------------------------------------------- gates


def _mean_distance(entry: dict[str, Any]) -> float | None:
    if entry.get("failed"):
        return None
    n = sum(entry[o]["scored_points"] for o in ORGANS)
    return sum(entry[o]["sum_distance_mm"] for o in ORGANS) / n if n else None


def gates(work: Path, out: Path) -> dict[str, Any]:
    recs = [json.loads(p.read_text()) for p in sorted((work / "scores").glob("*.json"))]
    if len(recs) != 20:
        raise SystemExit(f"expected 20 development pairs, found {len(recs)}")
    rigid = {r["pair"]: _mean_distance(r["rigid"]) for r in recs}
    table = {
        c: {r["pair"]: (_mean_distance(r[c]) if c in r else None) for r in recs} for c in CANDIDATES
    }
    medians = {
        c: (
            float(np.median([v for v in vals.values() if v is not None]))
            if any(v is not None for v in vals.values())
            else None
        )
        for c, vals in table.items()
    }
    ranked = sorted((m, CANDIDATES.index(c), c) for c, m in medians.items() if m is not None)
    chosen = ranked[0][2] if ranked else None
    result: dict[str, Any] = {
        "medians_mm": medians,
        "rigid_median_mm": float(np.median([v for v in rigid.values() if v is not None])),
        "chosen": chosen,
    }
    if chosen is None:
        result["outcome"] = "stop: no candidate completed"
    else:
        vals = table[chosen]
        done = [p for p, v in vals.items() if v is not None]
        rigid_med = float(np.median([rigid[p] for p in rigid if rigid[p] is not None]))
        acc = {
            "completed": len(done),
            "a_completed_ge_18": len(done) >= 18,
            "b_median_reduction": 1 - medians[chosen] / rigid_med,
            "b_ge_25pct": medians[chosen] <= 0.75 * rigid_med,
            "c_better_than_rigid": sum(vals[p] < rigid[p] for p in done if rigid[p] is not None),
            "d_worst_excess_mm": max((vals[p] - rigid[p]) for p in done if rigid[p] is not None),
        }
        acc["c_ge_15"] = acc["c_better_than_rigid"] >= 15
        acc["d_le_3mm"] = acc["d_worst_excess_mm"] <= 3.0
        acc["met"] = (
            acc["a_completed_ge_18"] and acc["b_ge_25pct"] and acc["c_ge_15"] and acc["d_le_3mm"]
        )
        strata = [
            r[chosen][o]
            for r in recs
            if chosen in r and not r[chosen].get("failed")
            for o in ORGANS
        ]
        nonzero = sum(1 for s in strata if s.get("spread_iqr_mm", 0) > 0)
        distinct = all(
            len(
                set(
                    json.loads((work / chosen / r["pair"] / "ensemble.json").read_text()).get(
                        "member_sha256", []
                    )
                )
            )
            == eb.MEMBERS
            for r in recs
            if chosen in r and not r[chosen].get("failed")
        )
        nd = {"strata": len(strata), "nonzero_iqr": nonzero, "members_distinct": distinct}
        nd["met"] = distinct and nonzero >= 0.9 * len(strata)
        patients = sorted({r["pair"].rsplit("_cbct", 1)[0] for r in recs})
        eligible = [
            p
            for p in patients
            if any(
                r["pair"].startswith(p)
                and chosen in r
                and not r[chosen].get("failed")
                and r[chosen][o]["eligible"]
                for r in recs
                for o in ORGANS
            )
        ]
        el = {"patients_with_eligible_stratum": len(eligible), "met": len(eligible) >= 7}
        result.update(accuracy_gate=acc, non_degeneracy_gate=nd, eligibility_check=el)
        result["outcome"] = (
            "pass: setting may be committed"
            if acc["met"] and nd["met"] and el["met"]
            else "stop: a development gate failed"
        )
    result["per_pair_mean_mm"] = {"rigid": rigid, **table}
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in result if k != "per_pair_mean_mm"}, indent=2))
    return result


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=("register", "score", "gates"))
    ap.add_argument("--candidate", choices=CANDIDATES)
    ap.add_argument("--dev", type=Path)
    ap.add_argument("--work", type=Path, required=True)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    if not json.loads(FEASIBILITY.read_text())["gate_met"]:
        raise SystemExit("feasibility gate not met; the protocol stops here")
    if a.command == "register":
        return register(a.candidate, a.dev, a.work)
    if a.command == "score":
        return score(a.dev, a.work)
    gates(a.work, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
