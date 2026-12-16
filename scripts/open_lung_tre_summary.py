"""Summarise landmark error on the open lung studies the way Learn2Reg does.

Usage::

    python scripts/open_lung_tre_summary.py           # write results/open_lung_tre/summary.json
    python scripts/open_lung_tre_summary.py --check   # exit 1 if the saved file is out of date
    python scripts/open_lung_tre_summary.py --abdomen-liver [--check]   # abdomen/liver study

Learn2Reg (Hering et al., IEEE TMI 2023) scores lung CT registration by target
registration error (TRE). Its evaluation code (github.com/MDL-UzL/L2R,
``evaluation/evaluation.py`` at commit 88475095) takes the mean landmark TRE of
each case, then reports over cases the mean, the standard deviation
(``numpy.std``, population form) and "TRE30", the 0.7 quantile of the per-case
means (``numpy.quantile``, linear interpolation), so the case value that only
the worst 30% of cases exceed. This script applies the same aggregation to the
saved per-landmark errors of the three lung backbones.

Our landmark error is the same quantity Learn2Reg calls TRE: the distance in mm
between the moving landmark and the fixed landmark mapped through the
(ensemble-mean) displacement. Learn2Reg also reports SDlogJ, the spread of the
log Jacobian determinant over the whole field; the studies did not save whole
fields, so SDlogJ is not reported. The cohorts here (Lung-DIR-QA, POPI) are not
Learn2Reg's lung data, so these numbers are not comparable with its leaderboard.

Every case with a complete record counts. A case whose run failed is listed by
name and left out, never filled in.
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import sys
from typing import Any

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "results", "open_lung_tre", "summary.json")
BACKBONES = (
    ("baseline", "results/open_lung"),
    ("elastix", "results/open_lung_elastix"),
    ("unigradicon", "results/open_lung_unigradicon"),
)
COHORTS = ("ldq", "popi")
L2R_SOURCE = "https://github.com/MDL-UzL/L2R/blob/88475095e35442087a24439ff34ec09f54bc7dac/evaluation/evaluation.py"


def _finite(values: list[Any]) -> np.ndarray:
    arr = np.asarray([np.nan if v is None else v for v in values], dtype=float)
    return arr[np.isfinite(arr)]


def case_means(backbone_dir: str, cohort: str) -> tuple[dict[str, dict[str, float]], list[str]]:
    """Per-case mean TRE and mean initial TRE; also the cases left out."""
    kept: dict[str, dict[str, float]] = {}
    missing: list[str] = []
    for path in sorted(glob.glob(os.path.join(ROOT, backbone_dir, "cases", f"{cohort}_*.json"))):
        record = json.load(open(path))
        case = record["case"]
        if record.get("status") != "complete":
            missing.append(case)
            continue
        values = record["readings"]["primary"]["values"]
        error = _finite(values["error_mm"])
        initial = _finite(values["initial_error_mm"])
        if error.size == 0:
            missing.append(case)
            continue
        kept[case] = {
            "landmarks": int(error.size),
            "mean_tre_mm": float(error.mean()),
            "mean_initial_tre_mm": float(initial.mean()),
        }
    return kept, sorted(missing)


def learn2reg_aggregate(per_case: list[float]) -> dict[str, float]:
    """Mean, population SD and TRE30 (0.7 quantile) of per-case mean TRE."""
    arr = np.asarray(per_case, dtype=float)
    return {
        "mean": float(arr.mean()),
        "std": float(arr.std()),
        "tre30": float(np.quantile(arr, 0.7)),
    }


def build() -> dict[str, Any]:
    out: dict[str, Any] = {
        "method": (
            "Learn2Reg aggregation: per-case mean landmark TRE, then mean, population SD and "
            "0.7 quantile (TRE30) over cases"
        ),
        "learn2reg_source": L2R_SOURCE,
        "not_reported": "SDlogJ (whole displacement fields were not saved)",
        "cohorts": {},
    }
    for cohort in COHORTS:
        per_backbone = {name: case_means(path, cohort) for name, path in BACKBONES}
        # A case any backbone attempted belongs to the cohort; a backbone with no
        # usable record for it lists it as left out.
        cohort_cases = set()
        for kept, missing in per_backbone.values():
            cohort_cases |= set(kept) | set(missing)
        per_backbone = {
            name: (kept, sorted(cohort_cases - set(kept)))
            for name, (kept, missing) in per_backbone.items()
        }
        block: dict[str, Any] = {"backbones": {}}
        for name, (kept, missing) in per_backbone.items():
            if not kept:
                continue
            tre = [v["mean_tre_mm"] for v in kept.values()]
            initial = [v["mean_initial_tre_mm"] for v in kept.values()]
            block["backbones"][name] = {
                "cases": len(kept),
                "left_out": missing,
                "landmarks": sum(v["landmarks"] for v in kept.values()),
                "tre": learn2reg_aggregate(tre),
                "initial_tre": learn2reg_aggregate(initial),
                "per_case": kept,
            }
        common = sorted(set.intersection(*(set(k) for k, _ in per_backbone.values())))
        block["common_cases"] = {
            "cases": len(common),
            "names": common,
            "tre": {
                name: learn2reg_aggregate([kept[c]["mean_tre_mm"] for c in common])
                for name, (kept, _) in per_backbone.items()
            },
            "initial_tre": learn2reg_aggregate(
                [per_backbone["elastix"][0][c]["mean_initial_tre_mm"] for c in common]
            ),
        }
        out["cohorts"][cohort] = block
    return out


AL_OUT = os.path.join(ROOT, "results", "abdomen_liver_tre", "summary.json")
AL_DIR = "results/abdomen_liver_elastix"


def build_abdomen_liver() -> dict[str, Any]:
    """Same aggregation for the elastix abdomen and liver study (primary reading)."""
    expected = json.load(open(os.path.join(ROOT, AL_DIR, "cohorts.json")))
    out: dict[str, Any] = {
        "method": (
            "Learn2Reg aggregation: per-case mean landmark TRE, then mean, population SD and "
            "0.7 quantile (TRE30) over cases; primary landmark reading"
        ),
        "learn2reg_source": L2R_SOURCE,
        "not_reported": "SDlogJ (whole displacement fields were not saved)",
        "cohorts": {},
    }
    for cohort in ("abd", "liv"):
        kept, _ = case_means(AL_DIR, cohort)
        tre = [v["mean_tre_mm"] for v in kept.values()]
        initial = [v["mean_initial_tre_mm"] for v in kept.values()]
        out["cohorts"][cohort] = {
            "cases": len(kept),
            "left_out": sorted(set(expected[cohort]) - set(kept)),
            "landmarks": sum(v["landmarks"] for v in kept.values()),
            "tre": learn2reg_aggregate(tre),
            "initial_tre": learn2reg_aggregate(initial),
            "per_case": kept,
        }
    return out


def _rounded(obj: Any) -> Any:
    if isinstance(obj, float):
        return round(obj, 6) if math.isfinite(obj) else None
    if isinstance(obj, dict):
        return {k: _rounded(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_rounded(v) for v in obj]
    return obj


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if the saved summary is stale")
    parser.add_argument("--abdomen-liver", action="store_true", help="the abdomen/liver study")
    args = parser.parse_args(argv)
    global OUT
    if args.abdomen_liver:
        OUT = AL_OUT
    try:
        data = build_abdomen_liver() if args.abdomen_liver else build()
    except (OSError, json.JSONDecodeError) as exc:
        print(f"open_lung_tre_summary.py: error: {_describe(exc)}", file=sys.stderr)
        return 2
    text = json.dumps(_rounded(data), indent=2, sort_keys=True) + "\n"
    if args.check:
        saved = open(OUT).read() if os.path.exists(OUT) else ""
        if saved != text:
            print(
                f"{os.path.relpath(OUT, ROOT)} is out of date; rerun without --check",
                file=sys.stderr,
            )
            return 1
        print(f"OK open lung TRE summary: {os.path.relpath(OUT, ROOT)} matches the case records")
        return 0
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w").write(text)
    print(f"wrote {os.path.relpath(OUT, ROOT)}")
    return 0


def _describe(exc: Exception) -> str:
    """One line for a file or JSON error."""
    if isinstance(exc, json.JSONDecodeError):
        return f"not valid JSON: {exc.msg} (line {exc.lineno})"
    if isinstance(exc, OSError) and exc.filename is not None:
        return f"{exc.strerror}: {exc.filename}"
    return str(exc)


if __name__ == "__main__":
    raise SystemExit(main())
