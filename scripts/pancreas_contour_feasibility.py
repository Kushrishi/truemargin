"""Feasibility gate (protocol section 4) on rigid alignment, development patients only.

Usage: python scripts/pancreas_contour_feasibility.py DEV_ROOT OUT_JSON

For each development patient and each of its two resampled CBCTs, the scored
area of each organ is computed on the planning-CT contour as released (rigid
alignment: the resampled CBCTs share the planning-CT grid). Scored region
(section 3): at least T + 2 mm inside the VOI (planning-CT ROI), more than T + 2 mm
from the other organ's manual CBCT contour, inside the CBCT reconstruction. The
"not from the planning contour's cut ends" rule is implied here: planning
contours extend past the VOI, so their cut faces lie on or outside the VOI edge
and are more than T + 2 mm from any scored point.

Gate: at least 8 of 10 patients with at least 5 cm2 of scored area in at least
one organ (on either CBCT). Uses no disagreement and no registration.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

from truemargin import pancreas_contour as pc

ROOT = Path(__file__).resolve().parents[1]
SPLIT = ROOT / "results/pancreas_contour/split.json"
THRESHOLD = ROOT / "results/pancreas_contour/threshold.json"
PLAN = {"small_bowel": "Bowel_sm_planCT", "stomach_duodenum": "Stomach_duo_planCT"}
CBCT = {"small_bowel": "Bowel_sm_CBCT", "stomach_duodenum": "Stomach_duo_CBCT"}
OTHER = {"small_bowel": "stomach_duodenum", "stomach_duodenum": "small_bowel"}
MIN_AREA_MM2 = 500.0
MIN_PATIENTS = 8


def _structures(patient_dir: Path):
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
            images.setdefault(ds.SeriesInstanceUID, f.parent)
    plan = [r for r in rts if "Bowel_sm_planCT" in r[1]]
    cbct = [r for r in rts if "Bowel_sm_CBCT" in r[1]]
    if len(plan) != 1 or len(cbct) != 2:
        raise RuntimeError(f"{patient_dir.name}: unexpected RTSTRUCT layout")
    return (plan[0][0], images[plan[0][2]]), [(c[0], images[c[2]]) for c in cbct]


def _same_grid(a: pc.Geometry, b: pc.Geometry) -> bool:
    return (
        a.shape == b.shape
        and np.allclose(a.origin, b.origin, atol=1e-3)
        and np.allclose(a.spacing, b.spacing, atol=1e-4)
        and np.allclose(a.direction, b.direction, atol=1e-6)
    )


def main(argv: list[str]) -> int:
    root, out = Path(argv[0]), Path(argv[1])
    dev = set(json.loads(SPLIT.read_text())["development_patients"])
    t_mm = json.loads(THRESHOLD.read_text())["T_mm"]
    rows = []
    for pdir in sorted(p for p in root.iterdir() if p.is_dir()):
        if pdir.name not in dev:
            raise SystemExit(f"refusing non-development patient {pdir.name}")
        (plan_rt, plan_dir), cbcts = _structures(pdir)
        g_plan = pc.read_image_geometry(plan_dir)
        plan = {n: pc.rasterise(c, g_plan) for n, c in pc.read_rtstruct(plan_rt).items()}
        voi = plan["ROI"]
        for scan, (rt, img_dir) in enumerate(cbcts, start=1):
            g = pc.read_image_geometry(img_dir)
            if not _same_grid(g, g_plan):
                raise RuntimeError(f"{pdir.name}: resampled CBCT {scan} not on planning grid")
            manual = {n: pc.rasterise(c, g) for n, c in pc.read_rtstruct(rt).items()}
            fov, pad = pc.reconstruction_mask(pc.read_image_array(img_dir))
            row = {"patient": pdir.name, "cbct": img_dir.name, "padding_fraction": pad}
            for organ in PLAN:
                row[f"{organ}_mm2"] = pc.scored_area_mm2(
                    plan[PLAN[organ]],
                    manual[CBCT[OTHER[organ]]],
                    voi,
                    float(t_mm[organ]),
                    g.sampling,
                    fov,
                )
            rows.append(row)
            print(json.dumps(row), flush=True)
    feasible = sorted(
        {
            r["patient"]
            for r in rows
            if max(r["small_bowel_mm2"], r["stomach_duodenum_mm2"]) >= MIN_AREA_MM2
        }
    )
    result = {
        "protocol": "docs/pancreas_contour_protocol.md section 4, feasibility gate",
        "T_mm": t_mm,
        "rows": rows,
        "patients_feasible": feasible,
        "patients_missing": sorted(dev - {r["patient"] for r in rows}),
        "gate_met": len(feasible) >= MIN_PATIENTS,
    }
    out.write_text(json.dumps(result, indent=2) + "\n")
    print("feasible", len(feasible), "of", len(dev), "gate_met", result["gate_met"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
