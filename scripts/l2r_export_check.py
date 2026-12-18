"""Check the Learn2Reg export end to end on Lung250M-4B training pairs.

Training pairs only (057 from L2R-LungCT, 012 from NLST); no test landmarks are
read. For each pair:

1. Build a smooth field on the 2 mm analysis grid from half of the pair's
   CorrField points (the other half is held back for scoring).
2. Make a stand-in Learn2Reg pair: resample both scans to the Learn2Reg voxel
   size (1.75 mm LungCT, 1.5 mm NLST) with a different crop for each scan, so the
   index maps are known.
3. Estimate both index maps from the images alone and export with those.
4. Score the held-back points twice: in the Lung250M-4B frame, and from the
   written file with Learn2Reg's own TRE formula.

Pass, set before the run: index maps within 0.5 mm of the truth at the grid
corners, rotation under 0.5 degrees, the right scan pairing picked over the
swapped one, and the two scores differ by at most
0.05 mm on average and 0.25 mm at the 95th percentile.

Usage: python scripts/l2r_export_check.py IMAGES_DIR CORRFIELD_DIR OUT_DIR
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from truemargin import l2r_export as lx
from truemargin import open_lung

PAIRS = {"057": 1.75, "012": 1.5}
SEED = 20261218
# Learn2Reg voxel (0, 0, 0) sits at these Lung250M-4B indices (mm): one crop
# starts outside the scan, as the larger Learn2Reg grids do.
STARTS = {"fixed": np.array([-6.0, 4.0, -3.0]), "moving": np.array([3.0, -5.0, 2.0])}
MARGIN_MM = 12.0


def _read(path: Path):
    import SimpleITK as sitk

    image = sitk.ReadImage(str(path))
    image.SetSpacing((1.0, 1.0, 1.0))
    image.SetOrigin((0.0, 0.0, 0.0))
    image.SetDirection((1, 0, 0, 0, 1, 0, 0, 0, 1))
    return image


def _geometry(image) -> open_lung.Geometry:
    return open_lung.Geometry(
        size_xyz=tuple(image.GetSize()),
        spacing_xyz=tuple(image.GetSpacing()),
        origin_xyz=tuple(image.GetOrigin()),
        direction=tuple(image.GetDirection()),
    )


def _field(points: np.ndarray, grid: open_lung.Geometry, shift: np.ndarray) -> np.ndarray:
    from scipy.interpolate import RBFInterpolator

    fixed, moving = points[:, :3], points[:, 3:]
    model = RBFInterpolator(
        fixed, moving - shift - fixed, neighbors=48, kernel="thin_plate_spline", smoothing=5.0
    )
    axes = [np.arange(n) * s for n, s in zip(grid.size_xyz, grid.spacing_xyz, strict=True)]
    z, y, x = np.meshgrid(axes[2], axes[1], axes[0], indexing="ij")
    flat = np.stack([x.ravel(), y.ravel(), z.ravel()], axis=1)
    u = np.concatenate([model(flat[i : i + 200_000]) for i in range(0, len(flat), 200_000)])
    return np.moveaxis(u.reshape(*z.shape, 3), -1, 0)


def _stand_in(image, start: np.ndarray, spacing: float):
    import SimpleITK as sitk

    extent = np.asarray(image.GetSize(), dtype=float) - 1.0
    size = [int(np.floor((extent[i] - start[i] + MARGIN_MM) / spacing)) for i in range(3)]
    out = sitk.Resample(
        image,
        size,
        sitk.Transform(),
        sitk.sitkLinear,
        tuple(float(v) for v in start),
        (spacing,) * 3,
        (1, 0, 0, 0, 1, 0, 0, 0, 1),
        -1024.0,
        sitk.sitkFloat32,
    )
    out.SetOrigin((0.0, 0.0, 0.0))
    truth = np.eye(4)
    truth[:3, :3] *= spacing
    truth[:3, 3] = start
    return out, truth


def check_pair(case: str, images: Path, corrfield: Path, out: Path) -> dict:
    started = time.time()
    fixed, moving = (_read(images / f"case_{case}_{k}.nii.gz") for k in (1, 2))
    fg, mg = _geometry(fixed), _geometry(moving)
    grid = open_lung.analysis_geometry(fg)
    shift = open_lung.centre_translation(fg, mg)
    points = np.loadtxt(corrfield / f"case_{case}.csv", delimiter=",")
    rng = np.random.default_rng(SEED)
    build = rng.random(len(points)) < 0.5
    pair = lx.RegisteredPair(_field(points[build], grid, shift), grid, shift, "forward")

    spacing = PAIRS[case]
    maps, truths, checks = {}, {}, {}
    metrics = []
    stand_ins = {}
    for scan, image in (("fixed", fixed), ("moving", moving)):
        stand_ins[scan], truths[scan] = _stand_in(image, STARTS[scan], spacing)
        found = lx.estimate_index_map(stand_ins[scan], image)
        maps[scan] = found["index_to_lung250"]
        metrics.append(found)
        size = np.asarray(stand_ins[scan].GetSize(), dtype=float) - 1.0
        corners = np.array(
            [[a, b, c, 1.0] for a in (0, size[0]) for b in (0, size[1]) for c in (0, size[2])]
        )
        corner_error = np.linalg.norm((corners @ (maps[scan] - truths[scan]).T)[:, :3], axis=1)
        checks[scan] = {
            "corner_error_mm_max": round(float(corner_error.max()), 3),
            "rotation_deg": round(found["rotation_deg"], 4),
        }
    # The map step must also tell which scan is which: fit the swapped pairing.
    swapped = [
        lx.estimate_index_map(stand_ins["fixed"], moving),
        lx.estimate_index_map(stand_ins["moving"], fixed),
    ]
    fit_metrics = {
        "_1": (sum(m["metric"] for m in metrics), max(m["rotation_deg"] for m in metrics)),
        "_2": (sum(m["metric"] for m in swapped), max(m["rotation_deg"] for m in swapped)),
    }
    checks["pairing"] = {
        "metric_right": round(fit_metrics["_1"][0], 4),
        "metric_swapped": round(fit_metrics["_2"][0], 4),
        "picked": lx.pick_pairing(fit_metrics),
    }
    target = lx.TargetPair(
        fixed_name=f"{case}a",
        moving_name=f"{case}b",
        fixed_size_xyz=tuple(stand_ins["fixed"].GetSize()),
        fixed_to_lung250=maps["fixed"],
        moving_to_lung250=maps["moving"],
        lung250_fixed_scan="_1",
    )
    disp = lx.export_field(pair, target)
    path = out / target.file_name
    lx.write_nifti(disp, path, (spacing,) * 3)
    try:
        import nibabel as nib

        written = nib.load(str(path)).get_fdata()  # how Learn2Reg reads it
    except ImportError:
        written = lx.read_nifti(path)

    held = points[~build]
    native = np.linalg.norm(pair.map_points(held[:, :3]) - held[:, 3:], axis=1)
    truth_target = lx.TargetPair(
        **{
            **target.__dict__,
            "fixed_to_lung250": truths["fixed"],
            "moving_to_lung250": truths["moving"],
        }
    )
    f_idx, m_idx = lx.l2r_points(truth_target, held[:, :3], held[:, 3:])
    exported = lx.l2r_tre(f_idx, m_idx, written, (spacing,) * 3)
    diff = np.abs(exported - native)
    result = {
        "case": case,
        "l2r_spacing_mm": spacing,
        "l2r_fixed_size_xyz": list(target.fixed_size_xyz),
        "points_build": int(build.sum()),
        "points_scored": int((~build).sum()),
        "index_maps": checks,
        "native_tre_mean_mm": round(float(native.mean()), 3),
        "learn2reg_tre_mean_mm": round(float(exported.mean()), 3),
        "difference_mean_mm": round(float(diff.mean()), 4),
        "difference_p95_mm": round(float(np.percentile(diff, 95)), 4),
        "difference_max_mm": round(float(diff.max()), 4),
        "file_mb": round(path.stat().st_size / 1e6, 1),
        "seconds": round(time.time() - started, 1),
    }
    result["passed"] = bool(
        all(
            checks[s]["corner_error_mm_max"] <= 0.5 and checks[s]["rotation_deg"] < 0.5
            for s in ("fixed", "moving")
        )
        and checks["pairing"]["picked"] == "_1"
        and result["difference_mean_mm"] <= 0.05
        and result["difference_p95_mm"] <= 0.25
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("images", type=Path)
    parser.add_argument("corrfield", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    results = [check_pair(case, args.images, args.corrfield, args.out) for case in PAIRS]
    text = json.dumps({"pairs": results, "passed": all(r["passed"] for r in results)}, indent=2)
    (args.out / "l2r_export_check.json").write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if all(r["passed"] for r in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
