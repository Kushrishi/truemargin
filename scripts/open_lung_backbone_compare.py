"""Paired comparison of the elastix backbone study with the frozen baseline study.

Usage::

    python scripts/open_lung_backbone_compare.py results/open_lung/cases \\
        results/open_lung_elastix/cases --out results/open_lung_elastix/compare.json

The comparisons are the ones fixed in ``docs/open_lung_elastix_protocol.md``:
for each cohort, over the cases that are complete in both studies (primary
landmark reading),

* accuracy: per-case mean landmark error, elastix minus baseline;
* ranking: per-case Spearman rho of spread against error, elastix minus
  baseline (each backbone's spread against its own error).

Each comparison reports the median paired difference, its case-bootstrap 95%
interval (the frozen bootstrap), the count of cases where elastix is better and
a two-sided sign test. The verdict reads only the interval. A paired case whose
rho is undefined in either study (constant values, or fewer than four landmarks
with both values) is left out of the ranking comparison and listed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import open_lung
from truemargin.scripting import require_records


def _records(directory: Path) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    for path in sorted(directory.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        key = (record["cohort"], record["case"])
        if key in out:
            raise ValueError(f"duplicate record {key}")
        out[key] = record
    return out


def _case_values(record: dict[str, Any]) -> tuple[float, float | None] | None:
    if record.get("status") != "complete":
        return None
    values = record["readings"]["primary"]["values"]
    error = np.asarray([np.nan if v is None else v for v in values["error_mm"]], dtype=float)
    spread = np.asarray([np.nan if v is None else v for v in values["spread_mm"]], dtype=float)
    if not np.isfinite(error).any():
        return None
    keep = np.isfinite(error) & np.isfinite(spread)
    rho = open_lung.case_metrics(error[keep], spread[keep])["rho"] if int(keep.sum()) >= 4 else None
    return float(np.mean(error[np.isfinite(error)])), rho


def _paired(differences: list[float], elastix_better: int, second: str) -> dict[str, Any]:
    from scipy.stats import binomtest

    if not differences:
        return {"status": "not_assessable", "cases": 0}
    interval = open_lung.bootstrap_median_interval(np.asarray(differences))
    nonzero = [d for d in differences if d != 0]
    return {
        "status": "complete",
        "cases": len(differences),
        "median_difference": float(np.median(differences)),
        "median_difference_95": interval,
        f"{second}_better_cases": elastix_better,
        "sign_test_two_sided_p": (
            float(binomtest(elastix_better, len(nonzero), 0.5).pvalue) if nonzero else None
        ),
    }


def compare(
    baseline_dir: Path, elastix_dir: Path, names: tuple[str, str] = ("baseline", "elastix")
) -> dict[str, Any]:
    """Paired comparison; ``names`` label the first and second study in every key."""
    first, second = names
    baseline, elastix = _records(baseline_dir), _records(elastix_dir)
    out: dict[str, Any] = {}
    for cohort, expected in (("popi", open_lung.POPI_CASES), ("ldq", open_lung.LDQ_CASES)):
        paired_cases, missing = [], []
        error_diff, rho_diff = [], []
        error_better = rho_better = 0
        rho_undefined: list[str] = []
        per_case: dict[str, Any] = {}
        for case in expected:
            b = baseline.get((cohort, case))
            e = elastix.get((cohort, case))
            bv = _case_values(b) if b is not None else None
            ev = _case_values(e) if e is not None else None
            if bv is None or ev is None:
                missing.append(case)
                continue
            paired_cases.append(case)
            per_case[case] = {
                f"{first}_mean_error_mm": bv[0],
                f"{second}_mean_error_mm": ev[0],
                f"{first}_spread_rho": bv[1],
                f"{second}_spread_rho": ev[1],
            }
            error_diff.append(ev[0] - bv[0])
            error_better += int(ev[0] < bv[0])
            if bv[1] is not None and ev[1] is not None:
                rho_diff.append(ev[1] - bv[1])
                rho_better += int(ev[1] > bv[1])
            else:
                rho_undefined.append(case)
        accuracy = _paired(error_diff, error_better, second)
        ranking = _paired(rho_diff, rho_better, second)
        if accuracy["status"] == "complete":
            low, high = accuracy["median_difference_95"]
            accuracy["verdict"] = (
                f"{second}_more_accurate"
                if high < 0
                else f"{first}_more_accurate" if low > 0 else "no_established_difference"
            )
            accuracy[f"{first}_median_case_mean_error_mm"] = float(
                np.median([per_case[c][f"{first}_mean_error_mm"] for c in paired_cases])
            )
            accuracy[f"{second}_median_case_mean_error_mm"] = float(
                np.median([per_case[c][f"{second}_mean_error_mm"] for c in paired_cases])
            )
        if ranking["status"] == "complete":
            low, high = ranking["median_difference_95"]
            ranking["verdict"] = (
                f"{second}_spread_ranks_better"
                if low > 0
                else f"{first}_spread_ranks_better" if high < 0 else "no_established_difference"
            )
        out[cohort] = {
            "paired_cases": len(paired_cases),
            "not_paired_case_ids": missing,
            "accuracy_mean_error": accuracy,
            "ranking_spread_rho": ranking,
            "ranking_rho_undefined_case_ids": rho_undefined,
            "cases": per_case,
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("baseline", type=Path)
    parser.add_argument("elastix", type=Path)
    parser.add_argument("--names", nargs=2, default=("baseline", "elastix"))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    require_records(args.baseline)
    require_records(args.elastix)
    result = compare(args.baseline, args.elastix, tuple(args.names))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for cohort, part in result.items():
        print(
            f"OPEN_LUNG_BACKBONE_COMPARE cohort={cohort} paired={part['paired_cases']} "
            f"accuracy={part['accuracy_mean_error'].get('verdict')} "
            f"ranking={part['ranking_spread_rho'].get('verdict')}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
