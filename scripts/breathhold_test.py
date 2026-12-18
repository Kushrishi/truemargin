"""Part 2 of docs/breathhold_elastix_protocol.md: the fresh 15-pair test.

    python scripts/breathhold_test.py inventory --out inv.json
    python scripts/breathhold_test.py register 054 par0049 forward --inventory inv.json --out f/
    python scripts/breathhold_test.py score 054 --fields fields/ --inventory inv.json --out records/
    python scripts/breathhold_test.py analyze records/ --write

``register`` runs the nine-member offset ensemble for one pair, setting and
direction; the forward job also runs Contrastive Discrepancy (three single
registrations). ``score`` reads the landmark file (fetched from the dataset's
GitHub repository at a pinned commit and checked against its git blob id) and
scores every setting of one pair. ``analyze`` applies the frozen hypotheses.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
import breathhold_tune as tune  # noqa: E402

from truemargin import breathhold as bh  # noqa: E402
from truemargin import combined_ranker, open_lung  # noqa: E402

LMS_COMMIT = "53598ca8f64b13aeb774bc6e6ace486f78d73688"
LMS_URL = (
    "https://raw.githubusercontent.com/multimodallearning/Lung250M-4B/"
    f"{LMS_COMMIT}/evaluation/lms_validation.pth"
)
LMS_GIT_BLOB = "e613ac27be4e5ec1d40ee77249797b949b1a011a"
TUNING = ROOT / "results" / "breathhold" / "tuning.json"
RESULT = ROOT / "results" / "breathhold" / "fresh_test.json"
PROTOCOL = "docs/breathhold_elastix_protocol.md"


TEST_FOLDERS = ("imagesTs", "masksTs")  # images and masks only; never the landmark file


def inventory(out: Path) -> dict:
    root = tune.DAV_ROOTS[0]
    files = {f: sorted(tune._list(root, f)) for f in TEST_FOLDERS}
    missing = [
        c
        for c in bh.TEST_CASES
        if any(f"case_{c}_{k}.nii.gz" not in files[f] for f in TEST_FOLDERS for k in "12")
    ]
    inv = dict(root=root, prefix="", files=files, test_cases_missing=missing)
    out.write_text(json.dumps(inv, indent=1) + "\n")
    print("fresh-test pairs missing:", missing)
    return inv


def frozen_setting() -> str:
    return json.loads(TUNING.read_text())["selection"]["chosen"]


def eligible_settings() -> list[str]:
    """H3 candidates: the settings that were eligible in tuning (at most 10% failed pairs)."""
    names = json.loads(TUNING.read_text())["selection"]["eligible"]
    return [s.name for s in bh.SETTINGS if s.name in names]


def _pair(case: str, inv: dict, work: Path) -> dict:
    if case not in bh.TEST_CASES:
        raise SystemExit(f"{case} is not a fresh-test pair")
    work.mkdir(parents=True, exist_ok=True)
    out = {}
    for k in ("1", "2"):
        name = f"case_{case}_{k}.nii.gz"
        img, sp = tune._read(tune._get(inv, "imagesTs", name, work))
        if not np.allclose(sp, 1.0, atol=0.01):
            raise SystemExit(f"{name}: spacing {sp}, expected 1 mm")
        out[f"image{k}"] = bh.pool2(img)
        out[f"mask{k}"] = bh.pool2(tune._read(tune._get(inv, "masksTs", name, work))[0] > 0) > 0.5
    return out


def register(case: str, setting: str, direction: str, inv: dict, out: Path) -> dict:
    s = bh.BY_NAME[setting]
    p = _pair(case, inv, out / "raw")
    fixed, moving, mask = (
        (p["image1"], p["image2"], p["mask1"])
        if direction == "forward"
        else (p["image2"], p["image1"], p["mask2"])
    )
    files = bh.fetch_parameter_files(out / "params")
    t0 = time.time()
    e = bh.ensemble(fixed, moving, s, files, fixed_mask_zyx=mask)
    meta = dict(
        case=case,
        setting=setting,
        direction=direction,
        complete=e["complete"],
        member_reasons=e["reasons"],
        member_seconds=e["seconds"],
        grid_zyx=list(fixed.shape),
    )
    if direction == "forward":
        try:
            meta["cd"] = bh.contrastive_discrepancy(fixed, moving, s, files, mask)
        except Exception as exc:
            meta["cd"] = dict(failure=f"{type(exc).__name__}: {exc}"[:300])
    meta["seconds"] = round(time.time() - t0, 1)
    stem = f"{case}_{setting}_{direction}"
    out.mkdir(parents=True, exist_ok=True)
    if e["complete"]:
        arrays = {"u_mean": e["u_mean"].astype(np.float32)}
        if direction == "forward":
            arrays["sigma"] = e["sigma"].astype(np.float32)
        np.savez_compressed(out / f"{stem}.npz", **arrays)
    (out / f"{stem}.json").write_text(json.dumps(meta) + "\n")
    print(json.dumps({k: v for k, v in meta.items() if k != "member_seconds"}), flush=True)
    return meta


def landmarks(path: Path) -> dict:
    """Load the landmark file after checking its git blob id."""
    import torch

    data = path.read_bytes()
    blob = hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest()
    if blob != LMS_GIT_BLOB:
        raise SystemExit(f"landmark file blob {blob} != {LMS_GIT_BLOB}")
    lms = torch.load(path, weights_only=True)
    return {k: np.asarray(v, dtype=np.float64) for k, v in lms.items()}


def fetch_landmarks(dest: Path) -> Path:
    if not dest.exists():
        with urllib.request.urlopen(LMS_URL, timeout=120) as r:  # noqa: S310
            dest.write_bytes(r.read())
    return dest


def _load(fields: Path, case: str, setting: str, direction: str) -> tuple[dict, dict | None]:
    stem = f"{case}_{setting}_{direction}"
    meta_path = fields / f"{stem}.json"
    if not meta_path.exists():
        return {"complete": False, "missing": True}, None
    meta = json.loads(meta_path.read_text())
    if not meta["complete"]:
        return meta, None
    with np.load(fields / f"{stem}.npz") as d:
        return meta, {k: d[k].astype(np.float64) for k in d.files}


def score(case: str, fields: Path, inv: dict, lms_path: Path, out: Path) -> dict:
    lms = landmarks(lms_path)[str(int(case))]
    p = _pair(case, inv, out / "raw")
    pf, pm = bh.to_grid_mm(lms[:, :3]), bh.to_grid_mm(lms[:, 3:6])
    keep = bh.inside(pf, p["image1"].shape)
    pf, pm = pf[keep], pm[keep]
    grid_pts = bh.mask_points_mm(p["mask1"])
    frozen = frozen_setting()
    record = dict(
        case=case,
        subset=bh.subset(case),
        inhale_exhale=case in bh.INHALE_EXHALE,
        landmarks=int(len(pf)),
        landmarks_outside_grid=int((~keep).sum()),
        initial_mean_error_mm=float(np.linalg.norm(pf - pm, axis=1).mean()),
        frozen_setting=frozen,
        settings={},
    )
    for s in bh.SETTINGS:
        fmeta, fwd = _load(fields, case, s.name, "forward")
        _, rev = _load(fields, case, s.name, "reverse")
        entry: dict = dict(forward_complete=fwd is not None, reverse_complete=rev is not None)
        entry["cd3_mm"] = fmeta.get("cd", {}).get("cd3_mm")
        entry["cd2"] = fmeta.get("cd", {}).get("cd2")
        if fwd is not None:
            err = bh.point_errors(fwd["u_mean"], pf, pm)
            entry["mean_error_mm"] = float(err.mean())
            entry["mean_spread_mm"] = float(bh.sample_field_scalar(fwd["sigma"], grid_pts).mean())
            if rev is not None:
                entry["mean_ice_mm"] = float(
                    np.nanmean(bh.ice_field(fwd["u_mean"], rev["u_mean"], grid_pts))
                )
            if s.name == frozen and rev is not None:
                spread = bh.sample_field_scalar(fwd["sigma"], pf)
                ice = bh.ice_field(fwd["u_mean"], rev["u_mean"], pf)
                ok = np.isfinite(ice)
                comb = combined_ranker.score(spread[ok], ice[ok])
                e = err[ok]
                record["ranking"] = dict(
                    landmarks=int(ok.sum()),
                    spread_rho=combined_ranker.case_rho(e, spread[ok]),
                    ice_rho=combined_ranker.case_rho(e, ice[ok]),
                    combined_rho=combined_ranker.case_rho(e, comb),
                    mean_error_mm=float(err.mean()),
                )
        record["settings"][s.name] = entry
    out.mkdir(parents=True, exist_ok=True)
    (out / f"case_{case}.json").write_text(json.dumps(record, indent=1) + "\n")
    return record


def _paired(diff: list[float], better: str) -> dict:
    d = np.asarray(diff, dtype=np.float64)
    ci = open_lung.bootstrap_median_interval(d)
    return dict(
        cases=int(len(d)),
        median_difference=float(np.median(d)),
        median_difference_95=ci,
        positive_cases=int((d > 0).sum()),
        verdict=better if ci[0] > 0 else ("reverse" if ci[1] < 0 else "not_established"),
    )


def _choose(rec: dict, key: str) -> str | None:
    vals = {k: v.get(key) for k, v in rec["settings"].items()}
    vals = {k: v for k, v in vals.items() if v is not None and np.isfinite(v)}
    return min(vals, key=lambda k: (vals[k], bh.BY_NAME[k].cost)) if vals else None


def analyze(folder: Path, write: bool) -> dict:
    recs = [json.loads(p.read_text()) for p in sorted(folder.rglob("case_*.json"))]
    ranked = [r for r in recs if "ranking" in r]
    out: dict = dict(
        protocol=PROTOCOL,
        frozen_setting=frozen_setting(),
        cases=len(recs),
        cases_ranked=len(ranked),
        missing=sorted(set(bh.TEST_CASES) - {r["case"] for r in recs}),
    )

    def hyp(rs: list[dict]) -> dict:
        rk = [r["ranking"] for r in rs]
        return dict(
            median_rho={
                k: float(np.median([x[f"{k}_rho"] for x in rk]))
                for k in ("combined", "spread", "ice")
            },
            h1_combined_minus_spread=_paired(
                [x["combined_rho"] - x["spread_rho"] for x in rk], "combined_better"
            ),
            h2_combined_minus_ice=_paired(
                [x["combined_rho"] - x["ice_rho"] for x in rk], "combined_better"
            ),
        )

    out["primary"] = hyp(ranked)
    out["by_group"] = {
        g: hyp([r for r in ranked if r["inhale_exhale"] == flag])
        for g, flag in (("inhale_exhale", True), ("nlst_follow_up", False))
        if sum(r["inhale_exhale"] == flag for r in ranked) >= 2
    }
    out["error_mm"] = dict(
        initial_mean=float(np.mean([r["initial_mean_error_mm"] for r in recs])),
        frozen_mean=float(np.mean([r["ranking"]["mean_error_mm"] for r in ranked])),
        paper_initial_17_validation_pairs=14.02,
    )
    improved = sum(r["ranking"]["mean_error_mm"] < r["initial_mean_error_mm"] for r in ranked)
    out["orientation_check"] = dict(
        pairs_improved=int(improved),
        pairs=len(ranked),
        passes=bool(improved >= len(ranked) - 2),
    )
    # H3: per-case setting selection
    sel: dict = {}
    candidates = set(eligible_settings())
    for r in recs:
        r = dict(r, settings={k: v for k, v in r["settings"].items() if k in candidates})
        errs = {k: v.get("mean_error_mm") for k, v in r["settings"].items()}
        if any(v is None for v in errs.values()):
            continue
        picks = dict(
            cd=_choose(r, "cd3_mm"),
            disagreement=_choose(r, "mean_spread_mm"),
            round_trip=_choose(r, "mean_ice_mm"),
            fixed=r["frozen_setting"],
            oracle=_choose(r, "mean_error_mm"),
        )
        if any(v is None for v in picks.values()):
            continue
        sel[r["case"]] = {k: dict(setting=v, error_mm=errs[v]) for k, v in picks.items()}
    if sel:
        e = {
            k: [sel[c][k]["error_mm"] for c in sel]
            for k in ("cd", "disagreement", "round_trip", "fixed", "oracle")
        }
        out["h3_selection"] = dict(
            cases=len(sel),
            mean_chosen_error_mm={k: float(np.mean(v)) for k, v in e.items()},
            # positive = disagreement's pick has lower error than CD's pick
            disagreement_vs_cd=_paired(
                list(np.subtract(e["cd"], e["disagreement"])), "disagreement_better"
            ),
            cd_vs_fixed=_paired(list(np.subtract(e["fixed"], e["cd"])), "cd_better"),
            disagreement_vs_fixed=_paired(
                list(np.subtract(e["fixed"], e["disagreement"])), "disagreement_better"
            ),
            round_trip_vs_fixed=_paired(
                list(np.subtract(e["fixed"], e["round_trip"])), "round_trip_better"
            ),
            per_case=sel,
        )
    out["records"] = recs
    if write:
        RESULT.parent.mkdir(parents=True, exist_ok=True)
        RESULT.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k not in ("records",)}, indent=1)[:4000])
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    r = sub.add_parser("register")
    r.add_argument("case")
    r.add_argument("setting", choices=sorted(bh.BY_NAME))
    r.add_argument("direction", choices=("forward", "reverse"))
    r.add_argument("--inventory", type=Path, required=True)
    r.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("score")
    s.add_argument("case")
    s.add_argument("--fields", type=Path, required=True)
    s.add_argument("--inventory", type=Path, required=True)
    s.add_argument("--landmarks", type=Path, required=True)
    s.add_argument("--out", type=Path, required=True)
    i = sub.add_parser("inventory")
    i.add_argument("--out", type=Path, required=True)
    f = sub.add_parser("fetch-landmarks")
    f.add_argument("--out", type=Path, required=True)
    a_ = sub.add_parser("analyze")
    a_.add_argument("folder", type=Path)
    a_.add_argument("--write", action="store_true")
    a = p.parse_args(argv)
    if a.action == "register":
        register(a.case, a.setting, a.direction, json.loads(a.inventory.read_text()), a.out)
    elif a.action == "score":
        score(a.case, a.fields, json.loads(a.inventory.read_text()), a.landmarks, a.out)
    elif a.action == "inventory":
        inventory(a.out)
    elif a.action == "fetch-landmarks":
        fetch_landmarks(a.out)
    else:
        analyze(a.folder, a.write)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
