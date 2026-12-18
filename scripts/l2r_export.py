"""Turn the Lung250M-4B fresh-test registrations into a Learn2Reg submission.

Run only after the fresh test's result is pushed. Two steps:

  map     python scripts/l2r_export.py map L2R_IMAGES LUNG250_IMAGES PAIRS.json TARGETS.json
          Fits the index maps from images alone (no landmark or keypoint file).
  export  python scripts/l2r_export.py export FIELDS RECORDS TARGETS.json OUT
          Writes disp_<fixed>_<moving>.nii.gz per pair and a manifest of hashes.

PAIRS.json lists {"case": "054", "fixed": "LungCT_0001_0000.nii.gz",
"moving": "LungCT_0001_0001.nii.gz", "lung250_fixed_scan": "_1"} entries. Which
Lung250M-4B scan is the Learn2Reg fixed image is checked, not assumed: the map
step fits both pairings and keeps the one whose images match clearly better
(see ``l2r_export.pick_pairing``); if that is unclear, it stops.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from truemargin import l2r_export as lx


def _read(path: Path):
    import SimpleITK as sitk

    return sitk.ReadImage(str(path))


def _name(file_name: str) -> str:
    # LungCT_0001_0000.nii.gz -> 0001
    return file_name.split("_")[1]


def build_targets(l2r_dir: Path, lung_dir: Path, pairs_path: Path, out: Path) -> list[dict]:
    targets = []
    for entry in json.loads(pairs_path.read_text(encoding="utf-8")):
        case = entry["case"]
        l2r_fixed, l2r_moving = _read(l2r_dir / entry["fixed"]), _read(l2r_dir / entry["moving"])
        lung = {k: _read(lung_dir / f"case_{case}_{k}.nii.gz") for k in ("1", "2")}
        fits = {}
        for scan, other in (("1", "2"), ("2", "1")):
            fixed = lx.estimate_index_map(l2r_fixed, lung[scan])
            moving = lx.estimate_index_map(l2r_moving, lung[other])
            fits[f"_{scan}"] = (fixed, moving)
        scan = lx.pick_pairing(
            {
                k: (f["metric"] + m["metric"], max(f["rotation_deg"], m["rotation_deg"]))
                for k, (f, m) in fits.items()
            }
        )
        if scan is None:
            raise RuntimeError(f"case {case}: scan pairing unclear; check by eye")
        if scan != entry.get("lung250_fixed_scan", scan):
            raise RuntimeError(f"case {case}: images say fixed is {scan}, pairs file disagrees")
        fixed, moving = fits[scan]
        target = lx.TargetPair(
            fixed_name=_name(entry["fixed"]),
            moving_name=_name(entry["moving"]),
            fixed_size_xyz=tuple(l2r_fixed.GetSize()),
            fixed_to_lung250=fixed["index_to_lung250"],
            moving_to_lung250=moving["index_to_lung250"],
            lung250_fixed_scan=scan,
        )
        targets.append(
            {
                "case": case,
                **target.to_json(),
                "fit": {
                    "fixed_rotation_deg": fixed["rotation_deg"],
                    "moving_rotation_deg": moving["rotation_deg"],
                    "fixed_metric": fixed["metric"],
                    "moving_metric": moving["metric"],
                },
                "l2r_spacing_xyz": fixed["l2r_spacing_xyz"],
            }
        )
    out.write_text(json.dumps(targets, indent=2) + "\n", encoding="utf-8")
    return targets


def export(fields: Path, records: Path, targets_path: Path, out: Path) -> dict:
    manifest = {}
    for entry in json.loads(targets_path.read_text(encoding="utf-8")):
        target = lx.TargetPair.from_json(entry)
        pair = lx.load_registered_pair(fields, records, entry["case"], target.needed_direction)
        disp = lx.export_field(pair, target)
        path = out / target.file_name
        lx.write_nifti(disp, path, tuple(entry["l2r_spacing_xyz"]))
        manifest[target.file_name] = {
            "case": entry["case"],
            "direction": target.needed_direction,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        }
    (out / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="step", required=True)
    m = sub.add_parser("map")
    for name in ("l2r_images", "lung250_images", "pairs", "targets"):
        m.add_argument(name, type=Path)
    e = sub.add_parser("export")
    for name in ("fields", "records", "targets", "out"):
        e.add_argument(name, type=Path)
    args = parser.parse_args(argv)
    if args.step == "map":
        build_targets(args.l2r_images, args.lung250_images, args.pairs, args.targets)
    else:
        args.out.mkdir(parents=True, exist_ok=True)
        export(args.fields, args.records, args.targets, args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
