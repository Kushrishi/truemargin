"""Compute the miss threshold T (protocol section 5) on development patients.

Usage: python scripts/pancreas_contour_t.py DEV_ROOT OUT_JSON

DEV_ROOT holds one folder per development patient (Pancreas-CT-CB_XXX), each with
the series unzipped into sub-folders. The script finds the RTSTRUCT that holds
both observers (ROI names BowelSmObs1/2, StomachDuoObs1/2, ROI), the image series
it references (the original-format CBCT), and computes T per organ. It refuses
any patient that is not in the development list of results/pancreas_contour/split.json.
The output records per-patient 95th percentiles, T, the code commit and the
SHA-256 of every input file, so T can be frozen with its hash.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from truemargin import pancreas_contour as pc

ORGANS = {
    "small_bowel": ("BowelSmObs1", "BowelSmObs2", ("StomachDuoObs1", "StomachDuoObs2")),
    "stomach_duodenum": ("StomachDuoObs1", "StomachDuoObs2", ("BowelSmObs1", "BowelSmObs2")),
}
SPLIT = Path(__file__).resolve().parents[1] / "results/pancreas_contour/split.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _find(patient_dir: Path):
    import pydicom

    rts, images = [], {}
    for f in sorted(patient_dir.rglob("*.dcm")):
        ds = pydicom.dcmread(f, stop_before_pixels=True)
        if ds.Modality == "RTSTRUCT":
            names = {r.ROIName for r in ds.StructureSetROISequence}
            if {"BowelSmObs1", "BowelSmObs2", "StomachDuoObs1", "StomachDuoObs2", "ROI"} <= names:
                rts.append((f, ds))
        elif ds.Modality == "CT":
            images.setdefault(ds.SeriesInstanceUID, f.parent)
    if len(rts) != 1:
        raise RuntimeError(
            f"{patient_dir.name}: expected one two-observer RTSTRUCT, found {len(rts)}"
        )
    path, ds = rts[0]
    ref = (
        ds.ReferencedFrameOfReferenceSequence[0]
        .RTReferencedStudySequence[0]
        .RTReferencedSeriesSequence[0]
        .SeriesInstanceUID
    )
    if ref not in images:
        raise RuntimeError(f"{patient_dir.name}: referenced image series not found")
    return path, images[ref]


def main(argv: list[str]) -> int:
    root, out = Path(argv[0]), Path(argv[1])
    dev = set(json.loads(SPLIT.read_text())["development_patients"])
    rows, inputs = [], {}
    for pdir in sorted(p for p in root.iterdir() if p.is_dir()):
        if pdir.name not in dev:
            raise SystemExit(f"refusing non-development patient {pdir.name}")
        rt_path, img_dir = _find(pdir)
        geom = pc.read_image_geometry(img_dir)
        contours = pc.read_rtstruct(rt_path)
        masks = {n: pc.rasterise(c, geom) for n, c in contours.items()}
        roi = masks["ROI"]
        for organ, (a, b, others) in ORGANS.items():
            other = masks[others[0]] | masks[others[1]]
            d = pc.observer_distances(masks[a], masks[b], other, roi, geom.sampling)
            rows.append(pc.PatientT(pdir.name, organ, int(d.size), pc.patient_percentile(d)))
            print(pdir.name, organ, d.size, round(rows[-1].p95_mm, 2), flush=True)
        for f in [rt_path, *sorted(img_dir.glob("*.dcm"))]:
            inputs[str(f.relative_to(root))] = _sha(f)
    missing = sorted(dev - {r.patient for r in rows})
    head = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=SPLIT.parent
    )
    result = {
        "protocol": "docs/pancreas_contour_protocol.md section 5",
        "code_commit": head.stdout.strip(),
        "development_patients_missing": missing,
        "rule": "T = max(equal-weight mean of per-patient 95th percentiles, 5 mm), per organ",
        "per_patient": [r.__dict__ for r in rows],
        "threshold": pc.threshold(rows),
        "inputs_sha256": inputs,
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2, allow_nan=True) + "\n")
    print(json.dumps(result["threshold"], indent=2))
    print("sha256", _sha(out))
    return 0 if not missing else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
