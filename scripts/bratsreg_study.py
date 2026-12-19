"""BraTS-Reg equal-cost study runner (``docs/bratsreg_equal_cost_protocol.md``).

Usage::

    # 1. Case list from member names only (local archive or the Zenodo URL).
    python scripts/bratsreg_study.py list --zip BraTSReg_Training_Data.zip \\
        --shards 10 --out cases.json
    # 2. Landmark reading check: images and landmark files only, no registration.
    python scripts/bratsreg_study.py qualify --zip BraTSReg_Training_Data.zip \\
        --cases cases.json --out qualify.json
    # 3. Both arms on some cases (18 network calls each), summaries only.
    python scripts/bratsreg_study.py case --zip URL_OR_PATH --cases cases.json \\
        --shard 0 --qualify qualify.json --weights Step_2_final.trch --out records

Nothing here writes coordinates or image data. Each case record holds, per
admissible reading, the per-case rho of each frozen score, mean errors and
landmark counts, plus SHA-256 of the archive members read.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import time
import zipfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import bratsreg as br


def _open_archive(source: str) -> Any:
    if source.startswith("https://"):
        from remotezip import RemoteZip

        for attempt in range(6):
            try:
                return RemoteZip(source)
            except Exception:
                if attempt == 5:
                    raise
                time.sleep(30 * (attempt + 1))
    return zipfile.ZipFile(source)


def _extract(archive: Any, member: str, folder: Path) -> tuple[Path, str]:
    target = folder / Path(member).name
    with archive.open(member) as src, target.open("wb") as dst:  # CRC checked on read
        shutil.copyfileobj(src, dst)
    return target, hashlib.sha256(target.read_bytes()).hexdigest()


def _read_image(path: Path) -> Any:
    import SimpleITK as sitk

    return sitk.ReadImage(str(path))


def same_grid(a: Any, b: Any) -> bool:
    return (
        tuple(a.GetSize()) == tuple(b.GetSize())
        and np.allclose(a.GetSpacing(), b.GetSpacing(), atol=1e-4)
        and np.allclose(a.GetOrigin(), b.GetOrigin(), atol=1e-3)
        and np.allclose(a.GetDirection(), b.GetDirection(), atol=1e-6)
    )


def load_case(archive: Any, files: br.CaseFiles, folder: Path) -> dict[str, Any]:
    """Images, paired raw landmark values and member hashes of one case."""
    import SimpleITK as sitk

    hashes = {}
    paths = {}
    for key in ("fixed_image", "moving_image", "fixed_landmarks", "moving_landmarks"):
        member = getattr(files, key)
        paths[key], hashes[member] = _extract(archive, member, folder)
    fixed = _read_image(paths["fixed_image"])
    moving = _read_image(paths["moving_image"])
    fixed_raw, moving_raw = br.pair(
        br.read_landmarks(paths["fixed_landmarks"].read_text(encoding="utf-8-sig")),
        br.read_landmarks(paths["moving_landmarks"].read_text(encoding="utf-8-sig")),
    )
    return {
        "fixed": fixed,
        "moving": moving,
        "fixed_zyx": sitk.GetArrayFromImage(fixed).astype(np.float64),
        "moving_zyx": sitk.GetArrayFromImage(moving).astype(np.float64),
        "fixed_raw": fixed_raw,
        "moving_raw": moving_raw,
        "sha256": hashes,
    }


def cmd_list(args: argparse.Namespace) -> None:
    with _open_archive(args.zip) as archive:
        names = archive.namelist()
    cases, excluded = br.cases_from_listing(names)
    ids = [c.case for c in cases]
    shards = [ids[i :: args.shards] for i in range(args.shards)]
    out = {
        "protocol": "docs/bratsreg_equal_cost_protocol.md",
        "expected_cases": br.EXPECTED_CASES,
        "cases": [c.__dict__ for c in cases],
        "excluded": excluded,
        "shards": [s for s in shards if s],
    }
    Path(args.out).write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(f"{len(cases)} cases, {len(excluded)} excluded, {len(out['shards'])} shards")


def _case_files(path: str) -> dict[str, br.CaseFiles]:
    listing = json.loads(Path(path).read_text(encoding="utf-8"))
    return {c["case"]: br.CaseFiles(**c) for c in listing["cases"]}


def qualify(archive: Any, files: dict[str, br.CaseFiles], workdir: Path) -> dict[str, Any]:
    counts = {r: {"fixed_hits": 0, "moving_hits": 0, "landmarks": 0} for r in br.READINGS}
    per_case: dict[str, Any] = {}
    excluded: dict[str, str] = {}
    for case, cf in files.items():
        folder = Path(tempfile.mkdtemp(prefix="bratsreg-q-", dir=workdir))
        try:
            data = load_case(archive, cf, folder)
            if not same_grid(data["fixed"], data["moving"]):
                excluded[case] = "grid_mismatch"
                continue
            n = len(data["fixed_raw"])
            per_case[case] = {"landmarks": n}
            for reading in br.READINGS:
                fi = br.to_index(data["fixed_raw"], reading, data["fixed"])
                mi = br.to_index(data["moving_raw"], reading, data["moving"])
                counts[reading]["fixed_hits"] += br.brain_hits(fi, data["fixed_zyx"])
                counts[reading]["moving_hits"] += br.brain_hits(mi, data["moving_zyx"])
                counts[reading]["landmarks"] += n
        except Exception as exc:  # reported, never read another way
            excluded[case] = f"load:{type(exc).__name__}:{exc}"
        finally:
            shutil.rmtree(folder, ignore_errors=True)
    admissible = br.admissible_readings(counts)
    return {
        "protocol": "docs/bratsreg_equal_cost_protocol.md",
        "rule": f"share on non-zero voxels >= {br.ADMISSIBLE_SHARE} in both scans, pooled",
        "counts": counts,
        "admissible": admissible,
        "primary": admissible[0] if admissible else None,
        "cases": per_case,
        "excluded": excluded,
    }


def cmd_qualify(args: argparse.Namespace) -> None:
    files = _case_files(args.cases)
    with _open_archive(args.zip) as archive:
        result = qualify(archive, files, Path(args.workdir or tempfile.gettempdir()))
    Path(args.out).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("admissible", "primary", "counts")}, indent=2))
    if not result["admissible"]:
        sys.exit("no admissible landmark reading: the study stops before any registration")


Ensemble = Callable[
    [np.ndarray, np.ndarray, tuple, float, np.ndarray], tuple[Any, Any, list[float]]
]


def network_ensemble(weights: Path) -> Ensemble:
    from truemargin import unigradicon_backbone as ub

    ub.check_weights(weights)
    net = ub.load_network(weights)

    def run(fixed, moving, spacing, diagonal, offsets):
        return ub.run_unigradicon_ensemble(
            net,
            fixed,
            moving,
            spacing=spacing,
            crop_diagonal_mm=diagonal,
            offsets_mm=offsets,
            modality="mri",
        )

    return run


def run_case(data: dict[str, Any], readings: list[str], ensemble: Ensemble) -> dict[str, Any]:
    """Both arms on one loaded case; per-reading coordinate-free summaries."""
    spacing = tuple(float(s) for s in data["fixed"].GetSpacing())
    shape = data["fixed_zyx"].shape
    diagonal = float(np.linalg.norm(np.asarray(shape[::-1]) * np.asarray(spacing)))
    arms: dict[str, Any] = {}
    members: dict[str, Any] = {}
    for arm in br.ARMS:
        offsets = br.arm_offsets(arm, shape, spacing)
        forward, reverse, seconds = ensemble(
            data["fixed_zyx"], data["moving_zyx"], spacing, diagonal, offsets
        )
        members[arm] = {
            "forward": list(forward.member_reasons),
            "reverse": list(reverse.member_reasons),
            "seconds": seconds,
        }
        arms[arm] = (forward, reverse)
    complete = all(f.complete and r.complete for f, r in arms.values())
    record: dict[str, Any] = {
        "members": members,
        "status": "complete" if complete else "member_failed",
    }
    if not complete:
        return record
    record["readings"] = {}
    for reading in readings:
        fi = br.to_index(data["fixed_raw"], reading, data["fixed"])
        mi = br.to_index(data["moving_raw"], reading, data["moving"])
        sp = np.asarray(spacing)
        identity = np.linalg.norm(fi * sp - mi * sp, axis=1)
        values = {
            arm: br.landmark_values(f.u_mean, f.sigma, r.u_mean, fi, mi, spacing)
            for arm, (f, r) in arms.items()
        }
        record["readings"][reading] = br.case_summary(values, identity)
    return record


def cmd_case(args: argparse.Namespace) -> None:
    listing = json.loads(Path(args.cases).read_text(encoding="utf-8"))
    files = {c["case"]: br.CaseFiles(**c) for c in listing["cases"]}
    chosen = listing["shards"][args.shard] if args.shard is not None else args.case
    q = json.loads(Path(args.qualify).read_text(encoding="utf-8"))
    readings = q["admissible"]
    if not readings:
        sys.exit("no admissible reading")
    ensemble = network_ensemble(Path(args.weights))
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    workdir = Path(args.workdir or tempfile.gettempdir())
    with _open_archive(args.zip) as archive:
        for case in chosen:
            started = time.time()
            record: dict[str, Any] = {"case": case, "primary_reading": q["primary"]}
            if case in q["excluded"]:
                record.update(status="excluded", reason=q["excluded"][case])
            else:
                folder = Path(tempfile.mkdtemp(prefix="bratsreg-", dir=workdir))
                try:
                    data = load_case(archive, files[case], folder)
                    record["sha256"] = data["sha256"]
                    record.update(run_case(data, readings, ensemble))
                except Exception as exc:
                    record.update(status="failed", reason=f"{type(exc).__name__}:{exc}")
                finally:
                    shutil.rmtree(folder, ignore_errors=True)
            record["seconds"] = round(time.time() - started, 1)
            (out / f"{case}.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
            print(case, record["status"], record["seconds"], flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("list")
    p.add_argument("--zip", required=True)
    p.add_argument("--shards", type=int, default=10)
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_list)
    p = sub.add_parser("qualify")
    p.add_argument("--zip", required=True)
    p.add_argument("--cases", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--workdir")
    p.set_defaults(func=cmd_qualify)
    p = sub.add_parser("case")
    p.add_argument("--zip", required=True)
    p.add_argument("--cases", required=True)
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--shard", type=int)
    group.add_argument("--case", nargs="+")
    p.add_argument("--qualify", required=True)
    p.add_argument("--weights", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--workdir")
    p.set_defaults(func=cmd_case)
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
