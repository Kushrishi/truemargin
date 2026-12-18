"""Part 1 of docs/breathhold_elastix_protocol.md: pick the breath-hold elastix setting.

    python scripts/breathhold_tune.py inventory --out inventory.json
    python scripts/breathhold_tune.py case 057 --inventory inventory.json --out out/
    python scripts/breathhold_tune.py select out/ --write

Only training pairs are fetched: images, lung masks and CorrField points. The
fresh-test landmark file lives in the dataset's GitHub repository and is never
touched here.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import quote, unquote

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from truemargin import breathhold  # noqa: E402

HOST = "https://cloud.imi.uni-luebeck.de"
SHARE = "s64fqbPpXNexBPP"  # public share named in the dataset's README
DAV_ROOTS = (f"{HOST}/public.php/dav/files/{SHARE}", f"{HOST}/public.php/webdav")
FOLDERS = ("imagesTr", "masksTr", "corrfieldTr")
RESULT = ROOT / "results" / "breathhold" / "tuning.json"
PROTOCOL = "docs/breathhold_elastix_protocol.md"


def _request(url: str, method: str = "GET", depth: str | None = None) -> bytes:
    req = urllib.request.Request(url, method=method)  # noqa: S310
    if "/webdav" in url:
        token = base64.b64encode(f"{SHARE}:".encode()).decode()
        req.add_header("Authorization", f"Basic {token}")
    if depth is not None:
        req.add_header("Depth", depth)
    last: Exception | None = None
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=600) as r:  # noqa: S310
                return r.read()
        except Exception as exc:  # pragma: no cover - network
            last = exc
            time.sleep(15 * (attempt + 1))
    raise RuntimeError(f"{method} {url} failed: {last}")


def _list(root: str, path: str) -> list[str]:
    body = _request(f"{root}/{quote(path)}", "PROPFIND", depth="1")
    hrefs = [unquote(e.text or "") for e in ET.fromstring(body).iter("{DAV:}href")]
    return [h.rstrip("/").rsplit("/", 1)[-1] for h in hrefs[1:]]


def inventory(out: Path) -> dict:
    """Find the share's training folders; refuse to look anywhere else."""
    for root in DAV_ROOTS:
        try:
            top = _list(root, "")
        except RuntimeError as exc:
            print(f"{root}: {exc}")
            continue
        print("share root:", top)
        prefix = ""
        if not set(FOLDERS) & set(top):
            nested = [t for t in top if set(FOLDERS) <= set(_list(root, t))]
            if not nested:
                raise SystemExit(f"training folders not found under {top}")
            prefix = nested[0] + "/"
        files = {f: sorted(_list(root, prefix + f)) for f in FOLDERS}
        inv = dict(root=root, prefix=prefix, files=files)
        missing = [
            c
            for c in breathhold.DEV_CASES
            if f"case_{c}_1.nii.gz" not in files["imagesTr"]
            or f"case_{c}_2.nii.gz" not in files["imagesTr"]
            or f"case_{c}.csv" not in files["corrfieldTr"]
        ]
        inv["dev_cases_missing"] = missing
        out.write_text(json.dumps(inv, indent=1) + "\n")
        print("development pairs missing:", missing)
        return inv
    raise SystemExit("share not reachable")


def _get(inv: dict, folder: str, name: str, dest: Path) -> Path:
    path = dest / name
    if not path.exists():
        path.write_bytes(_request(f"{inv['root']}/{quote(inv['prefix'] + folder + '/' + name)}"))
    return path


def _read(path: Path) -> tuple[np.ndarray, tuple[float, ...]]:
    import SimpleITK as sitk

    image = sitk.ReadImage(str(path))
    return sitk.GetArrayFromImage(image), tuple(image.GetSpacing())


def run_case(case: str, inv: dict, out: Path) -> dict:
    if case not in breathhold.DEV_CASES:
        raise SystemExit(f"{case} is not a development pair")
    work = out / "raw"
    work.mkdir(parents=True, exist_ok=True)
    fixed, sp_f = _read(_get(inv, "imagesTr", f"case_{case}_1.nii.gz", work))
    moving, sp_m = _read(_get(inv, "imagesTr", f"case_{case}_2.nii.gz", work))
    if not (np.allclose(sp_f, 1.0, atol=0.01) and np.allclose(sp_m, 1.0, atol=0.01)):
        raise SystemExit(f"case {case}: spacing {sp_f} {sp_m}, expected 1 mm")
    mask_name = f"case_{case}_1.nii.gz"
    mask = None
    if mask_name in inv["files"]["masksTr"]:
        mask = breathhold.pool2(_read(_get(inv, "masksTr", mask_name, work))[0] > 0) > 0.5
    cf = np.loadtxt(_get(inv, "corrfieldTr", f"case_{case}.csv", work), delimiter=",")
    f2, m2 = breathhold.pool2(fixed), breathhold.pool2(moving)
    pf, pm = breathhold.to_grid_mm(cf[:, :3]), breathhold.to_grid_mm(cf[:, 3:6])
    keep = breathhold.inside(pf, f2.shape)
    pf, pm = pf[keep], pm[keep]
    record = dict(
        case=case,
        subset=breathhold.subset(case),
        points=int(len(pf)),
        points_outside_grid=int((~keep).sum()),
        initial_mean_error_mm=float(np.linalg.norm(pf - pm, axis=1).mean()),
        settings={},
    )
    files = breathhold.fetch_parameter_files(out / "params")
    for s in breathhold.SETTINGS:
        t0 = time.time()
        try:
            if s.mask and mask is None:
                raise RuntimeError("no lung mask for this pair")
            field = breathhold.register(f2, m2, s, files, fixed_mask_zyx=mask)
            err = breathhold.point_errors(field, pf, pm)
            record["settings"][s.name] = dict(
                mean_error_mm=float(err.mean()),
                median_error_mm=float(np.median(err)),
                seconds=round(time.time() - t0, 1),
            )
        except Exception as exc:
            record["settings"][s.name] = dict(
                mean_error_mm=None,
                failure=f"{type(exc).__name__}: {exc}"[:300],
                seconds=round(time.time() - t0, 1),
            )
        print(case, s.name, record["settings"][s.name], flush=True)
    (out / f"case_{case}.json").write_text(json.dumps(record, indent=1) + "\n")
    return record


def run_select(folder: Path, write: bool) -> dict:
    records = [json.loads(p.read_text()) for p in sorted(folder.rglob("case_*.json"))]
    per_case = {
        r["case"]: {k: v["mean_error_mm"] for k, v in r["settings"].items()} for r in records
    }
    missing = sorted(set(breathhold.DEV_CASES) - set(per_case))
    result = dict(
        protocol=PROTOCOL,
        data="Lung250M-4B training pairs (CC-BY subsets), CorrField correspondences",
        missing_cases=missing,
        selection=breathhold.select(per_case),
        by_subset={
            sub: breathhold.select(
                {c: v for c, v in per_case.items() if breathhold.subset(c) == sub}
            )
            for sub in sorted({breathhold.subset(c) for c in per_case})
        },
        initial_median_mean_error_mm=float(
            np.median([r["initial_mean_error_mm"] for r in records])
        ),
        cases=records,
    )
    if write:
        RESULT.parent.mkdir(parents=True, exist_ok=True)
        RESULT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result["selection"], indent=1))
    return result


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="action", required=True)
    i = sub.add_parser("inventory")
    i.add_argument("--out", type=Path, required=True)
    c = sub.add_parser("case")
    c.add_argument("case")
    c.add_argument("--inventory", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("select")
    s.add_argument("folder", type=Path)
    s.add_argument("--write", action="store_true")
    a = p.parse_args(argv)
    if a.action == "inventory":
        inventory(a.out)
    elif a.action == "case":
        a.out.mkdir(parents=True, exist_ok=True)
        run_case(a.case, json.loads(a.inventory.read_text()), a.out)
    else:
        run_select(a.folder, a.write)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
