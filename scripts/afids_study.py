"""AFIDs round-trip test runner (``docs/afids_round_trip_protocol.md``).

Usage::

    python scripts/afids_study.py list --fiducials afids-data --images openneuro \\
        --shards 6 --out subjects.json
    python scripts/afids_study.py case --subjects subjects.json --shard 0 \\
        --fiducials afids-data --images openneuro --template template_T1w.nii.gz \\
        --weights Step_2_final.trch --out records

``--images`` holds one folder per OpenNeuro dataset id. Each subject is
prealigned to the template with the frozen affine, then run through both arms
with the BraTS-Reg study's unchanged ``run_case`` (template fixed, subject
moving, fiducials in template LPS). Only coordinate-free per-subject summaries
are written.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import time
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import afids

SCRIPTS = Path(__file__).resolve().parent


def _load(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BRATS = _load("bratsreg_study")


def _rel(root: Path) -> list[str]:
    return sorted(
        str(p.relative_to(root)) for p in root.rglob("*") if p.is_file() or p.is_symlink()
    )


def cmd_list(args: argparse.Namespace) -> None:
    fid_root, img_root = Path(args.fiducials), Path(args.images)
    fid = _rel(fid_root)
    images = {c: _rel(img_root / ds) for c, ds in afids.COHORTS.items() if (img_root / ds).exists()}
    template = afids.template_fiducials(fid)
    subjects, excluded = afids.subjects(fid, images)
    ids = [f"{s.cohort}:{s.subject}" for s in subjects]
    out = {
        "protocol": "docs/afids_round_trip_protocol.md",
        "template_fiducials": template,
        "subjects": [s.__dict__ for s in subjects],
        "excluded": excluded,
        "shards": [s for s in (ids[i :: args.shards] for i in range(args.shards)) if s],
    }
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"{len(subjects)} subjects, {len(excluded)} excluded")


def load_subject(
    template_image: Any,
    template_lps: tuple[list[str], np.ndarray],
    subject: afids.Subject,
    fid_root: Path,
    img_root: Path,
) -> dict[str, Any]:
    import SimpleITK as sitk

    image_path = img_root / afids.COHORTS[subject.cohort] / subject.image
    fid_path = fid_root / subject.fiducials
    hashes = {
        str(p.name): hashlib.sha256(p.read_bytes()).hexdigest() for p in (image_path, fid_path)
    }
    moving = sitk.ReadImage(str(image_path))
    if moving.GetDimension() != 3:
        raise ValueError("T1w must be 3-D")
    fixed_lps, moving_lps = afids.pair(
        template_lps, afids.read_fcsv(fid_path.read_text(encoding="utf-8-sig"))
    )
    transform = afids.prealign(template_image, moving)
    resampled, moving_in_template = afids.to_template(template_image, moving, transform, moving_lps)
    return {
        "fixed": template_image,
        "moving": template_image,  # the subject now lives on the template grid
        "fixed_zyx": sitk.GetArrayFromImage(template_image).astype(np.float64),
        "moving_zyx": sitk.GetArrayFromImage(resampled).astype(np.float64),
        "fixed_raw": fixed_lps,
        "moving_raw": moving_in_template,
        "sha256": hashes,
    }


def cmd_case(args: argparse.Namespace) -> None:
    import SimpleITK as sitk

    listing = json.loads(Path(args.subjects).read_text(encoding="utf-8"))
    by_id = {f"{s['cohort']}:{s['subject']}": afids.Subject(**s) for s in listing["subjects"]}
    fid_root, img_root = Path(args.fiducials), Path(args.images)
    template_image = sitk.ReadImage(args.template)
    template_lps = afids.read_fcsv(
        (fid_root / listing["template_fiducials"]).read_text(encoding="utf-8-sig")
    )
    ensemble = BRATS.network_ensemble(Path(args.weights))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for key in listing["shards"][args.shard]:
        started = time.time()
        subject = by_id[key]
        record: dict[str, Any] = {"cohort": subject.cohort, "case": subject.subject}
        try:
            data = load_subject(template_image, template_lps, subject, fid_root, img_root)
            record["sha256"] = data.pop("sha256")
            record.update(BRATS.run_case(data, ["physical"], ensemble))
        except Exception as exc:
            record.update(status="failed", reason=f"{type(exc).__name__}:{exc}")
        record["seconds"] = round(time.time() - started, 1)
        name = f"{subject.cohort}_{subject.subject}.json"
        (out / name).write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
        print(key, record["status"], record["seconds"], flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("list")
    p.add_argument("--fiducials", required=True)
    p.add_argument("--images", required=True)
    p.add_argument("--shards", type=int, default=6)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("case")
    p.add_argument("--subjects", required=True)
    p.add_argument("--shard", type=int, required=True)
    p.add_argument("--fiducials", required=True)
    p.add_argument("--images", required=True)
    p.add_argument("--template", required=True)
    p.add_argument("--weights", required=True)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_case)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
