"""Exploratory repeatability check of the AFIDs affine step (spent data).

Plan: docs/afids_affine_repeatability_plan.md. Only parameter hashes, mean
fiducial errors and run facts are written.

Usage::

    python scripts/afids_affine_repeat.py --subjects subjects.json \\
        --fiducials afids-data --images openneuro --template template_T1w.nii.gz \\
        --repeats 3 --out repeat.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import time
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import afids

PICKED = [
    "SNSX:sub-C001",
    "SNSX:sub-C003",
    "SNSX:sub-C006",
    "SNSX:sub-C008",
    "LHSCPD:sub-107",
    "LHSCPD:sub-118",
    "LHSCPD:sub-127",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def params_hash(transform: Any) -> str:
    values = np.asarray(transform.GetParameters(), dtype=np.float64)
    fixed = np.asarray(transform.GetFixedParameters(), dtype=np.float64)
    return hashlib.sha256(values.tobytes() + fixed.tobytes()).hexdigest()


def cpu_model() -> str:
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor()


def main() -> None:
    import SimpleITK as sitk

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("subjects", "fiducials", "images", "template", "out"):
        parser.add_argument(f"--{name}", required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()

    listing = json.loads(Path(args.subjects).read_text(encoding="utf-8"))
    by_id = {f"{s['cohort']}:{s['subject']}": afids.Subject(**s) for s in listing["subjects"]}
    fid_root, img_root = Path(args.fiducials), Path(args.images)
    template_path = Path(args.template)
    template = sitk.ReadImage(str(template_path))
    template_file = fid_root / listing["template_fiducials"]
    template_lps = afids.read_fcsv(template_file.read_text(encoding="utf-8-sig"))
    default_threads = sitk.ProcessObject.GetGlobalDefaultNumberOfThreads()
    out: dict[str, Any] = {
        "plan": "docs/afids_affine_repeatability_plan.md",
        "cpu_count": os.cpu_count(),
        "cpu_model": cpu_model(),
        "simpleitk": sitk.Version.VersionString(),
        "default_threads": default_threads,
        "template_sha256": sha(template_path),
        "template_fiducials_sha256": sha(template_file),
        "subjects": [],
    }
    for key in PICKED:
        subject = by_id[key]
        image_path = img_root / afids.COHORTS[subject.cohort] / subject.image
        fid_path = fid_root / subject.fiducials
        moving = sitk.ReadImage(str(image_path))
        fixed_lps, moving_lps = afids.pair(
            template_lps, afids.read_fcsv(fid_path.read_text(encoding="utf-8-sig"))
        )
        row: dict[str, Any] = {
            "subject": key,
            "image_sha256": sha(image_path),
            "fiducials_sha256": sha(fid_path),
            "calls": [],
        }
        for setting, threads in (("default", default_threads), ("one_thread", 1)):
            sitk.ProcessObject.SetGlobalDefaultNumberOfThreads(threads)
            for repeat in range(args.repeats):
                started = time.time()
                transform = afids.prealign(template, moving)
                _, points = afids.to_template(template, moving, transform, moving_lps)
                error = float(np.mean(np.linalg.norm(points - fixed_lps, axis=1)))
                row["calls"].append(
                    {
                        "setting": setting,
                        "threads": threads,
                        "repeat": repeat,
                        "params_sha256": params_hash(transform),
                        "affine_error_mm": error,
                        "seconds": round(time.time() - started, 1),
                    }
                )
                print(key, setting, repeat, round(error, 4), flush=True)
        sitk.ProcessObject.SetGlobalDefaultNumberOfThreads(default_threads)
        out["subjects"].append(row)
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
