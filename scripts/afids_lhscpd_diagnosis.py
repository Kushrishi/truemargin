"""Exploratory: why did uniGradICON fail on AFIDs LHSCPD? (spent data, nothing claimed)

The AFIDs round-trip test (docs/afids_round_trip_result.md) failed its
registration gate on the LHSCPD cohort only. Two candidate causes are checked
on already-used subjects, one unshifted network call per variant:

* ``as_run``: the input exactly as in the test.
* ``clip``: the subject's intensities capped at the 90th percentile of its
  non-zero voxels, which flattens gadolinium-enhanced vessels and dura.
* ``coverage``: the template zeroed wherever the resampled subject is empty
  (LHSCPD scans cover about 17 cm head to foot, so the template shows more).
* ``both``: clip and coverage together.

Subjects were picked from the spent test by name before any variant ran: eight
LHSCPD subjects whose affine alone left them under 8 mm, and four SNSX
controls. Only per-subject mean fiducial errors (mm) are written.

Usage::

    python scripts/afids_lhscpd_diagnosis.py --subjects subjects.json \\
        --fiducials afids-data --images openneuro --template template_T1w.nii.gz \\
        --weights Step_2_final.trch --out diagnosis.json
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import afids
from truemargin import bratsreg as br

PICKED = [
    "LHSCPD:sub-107",
    "LHSCPD:sub-113",
    "LHSCPD:sub-118",
    "LHSCPD:sub-122",
    "LHSCPD:sub-124",
    "LHSCPD:sub-125",
    "LHSCPD:sub-127",
    "LHSCPD:sub-141",
    "SNSX:sub-C001",
    "SNSX:sub-C003",
    "SNSX:sub-C006",
    "SNSX:sub-C008",
]
VARIANTS = ("as_run", "clip", "coverage", "both")
CLIP_PERCENTILE = 90.0


def variant_inputs(fixed: np.ndarray, moving: np.ndarray, name: str):
    """Fixed and moving arrays for one variant."""
    f, m = fixed.copy(), moving.copy()
    if name in ("clip", "both"):
        inside = m[m > 0]
        if inside.size:
            m = np.minimum(m, np.percentile(inside, CLIP_PERCENTILE))
    if name in ("coverage", "both"):
        f[moving <= 0] = 0.0
    return f, m


def mean_error(forward: np.ndarray, data: dict[str, Any], spacing) -> float:
    fi = br.to_index(data["fixed_raw"], "physical", data["fixed"])
    mi = br.to_index(data["moving_raw"], "physical", data["moving"])
    zero = np.zeros(forward.shape[1:])
    values = br.landmark_values(forward, zero, forward, fi, mi, spacing)
    return float(np.nanmean(values["error_mm"]))


def main() -> None:
    import importlib.util

    import SimpleITK as sitk

    from truemargin import unigradicon_backbone as ub

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("subjects", "fiducials", "images", "template", "weights", "out"):
        parser.add_argument(f"--{name}", required=True)
    args = parser.parse_args()

    spec = importlib.util.spec_from_file_location(
        "afids_study", Path(__file__).resolve().parent / "afids_study.py"
    )
    assert spec is not None and spec.loader is not None
    study = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(study)

    listing = json.loads(Path(args.subjects).read_text(encoding="utf-8"))
    by_id = {f"{s['cohort']}:{s['subject']}": afids.Subject(**s) for s in listing["subjects"]}
    fid_root, img_root = Path(args.fiducials), Path(args.images)
    template_image = sitk.ReadImage(args.template)
    template_lps = afids.read_fcsv(
        (fid_root / listing["template_fiducials"]).read_text(encoding="utf-8-sig")
    )
    ub.check_weights(Path(args.weights))
    net = ub.load_network(Path(args.weights))

    rows = []
    for key in PICKED:
        subject = by_id[key]
        data = study.load_subject(template_image, template_lps, subject, fid_root, img_root)
        spacing = tuple(float(s) for s in data["fixed"].GetSpacing())
        fi = br.to_index(data["fixed_raw"], "physical", data["fixed"])
        mi = br.to_index(data["moving_raw"], "physical", data["moving"])
        sp = np.asarray(spacing)
        row: dict[str, Any] = {
            "subject": key,
            "identity": float(np.mean(np.linalg.norm(fi * sp - mi * sp, axis=1))),
            "coverage_share": float(np.mean(data["moving_zyx"] > 0)),
        }
        for name in VARIANTS:
            started = time.time()
            f, m = variant_inputs(data["fixed_zyx"], data["moving_zyx"], name)
            forward, _ = ub.register_member(
                net, f, m, spacing=spacing, offset_xyz=np.zeros(3), modality="mri"
            )
            row[name] = mean_error(forward, data, spacing)
            print(key, name, round(row[name], 2), round(time.time() - started, 1), flush=True)
        rows.append(row)

    out = {
        "note": "exploratory, spent data; see docs/afids_round_trip_result.md",
        "clip_percentile": CLIP_PERCENTILE,
        "rows": rows,
    }
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
