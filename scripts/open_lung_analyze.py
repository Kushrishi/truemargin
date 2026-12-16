"""Aggregate open lung-CT case records under the frozen protocol.

Usage::

    python scripts/open_lung_analyze.py results/open_lung/cases --out results/open_lung/summary.json

Reads one JSON record per case written by ``scripts/open_lung_run_case.py`` and
applies ``docs/open_lung_landmark_protocol.md``: per-cohort primary ranking
analysis, paired comparator differences, blind spots, the Lung-DIR-QA index
sensitivity reading, registration-accuracy context and the secondary split
conformal calibration. No setting is chosen here from outcomes.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import hierarchical_conformal as hcp
from truemargin import open_lung
from truemargin.scripting import require_records

SIGNAL_FIELDS = {
    "spread": "spread_mm",
    "ice": "ice_mm",
    "residual": "residual",
    "jacobian": "jacobian_deviation",
    "displacement": "displacement_mm",
}
COHORTS = {"popi": open_lung.POPI_CASES, "ldq": open_lung.LDQ_CASES}
# Pre-registered readings per cohort; cohorts not listed have the primary only.
READINGS = {
    "ldq": ["primary", "sensitivity_all_zero_based"],
    "liv": ["primary", "sensitivity_one_based", "sensitivity_z_one_based"],
}
CALIBRATION_SIGNALS = ("spread", "ice", "displacement")
NOMINAL_COVERAGES = (0.90, 0.95)


def _array(values: list[Any] | None) -> np.ndarray | None:
    if values is None:
        return None
    return np.asarray([np.nan if v is None else float(v) for v in values], dtype=np.float64)


def case_signals(reading: dict[str, Any]) -> dict[str, Any]:
    """Per-signal case metrics; landmarks where a comparator is undefined are dropped
    for that comparator only and counted."""
    values = reading["values"]
    error = _array(values["error_mm"])
    assert error is not None
    out: dict[str, Any] = {}
    for name, field in SIGNAL_FIELDS.items():
        score = _array(values.get(field))
        if score is None:
            out[name] = {"status": "failed", "rho": None, "normalized_aurc": None}
            continue
        keep = np.isfinite(score) & np.isfinite(error)
        if keep.sum() < 4:
            out[name] = {"status": "failed", "rho": None, "normalized_aurc": None}
            continue
        metrics = open_lung.case_metrics(error[keep], score[keep])
        metrics["landmarks_undefined"] = int(np.sum(~keep))
        out[name] = metrics
    return out


def accuracy_context(reading: dict[str, Any]) -> dict[str, float]:
    error = _array(reading["values"]["error_mm"])
    initial = _array(reading["values"]["initial_error_mm"])
    assert error is not None and initial is not None
    return {
        "mean_initial_error_mm": float(np.mean(initial)),
        "mean_error_mm": float(np.mean(error)),
        "median_error_mm": float(np.median(error)),
        "p90_error_mm": float(np.quantile(error, 0.9)),
    }


def calibration(records: dict[str, dict[str, Any]], reading_name: str) -> dict[str, Any]:
    """Secondary split conformal analysis on Lung-DIR-QA.

    Odd case numbers calibrate, even case numbers evaluate. Each case is one
    exchangeability group (equal case weight, the frozen M6 construction).
    """
    calibrate = [f"case{i}" for i in range(1, 31, 2)]
    evaluate = [f"case{i}" for i in range(2, 31, 2)]
    out: dict[str, Any] = {"calibration_cases": calibrate, "evaluation_cases": evaluate}
    for signal in CALIBRATION_SIGNALS:
        field = SIGNAL_FIELDS[signal]
        groups: dict[str, tuple[np.ndarray, np.ndarray]] = {}
        missing = []
        for case_id in calibrate + evaluate:
            record = records.get(case_id)
            if record is None or record.get("status") != "complete":
                missing.append(case_id)
                continue
            values = record["readings"][reading_name]["values"]
            error, score = _array(values["error_mm"]), _array(values.get(field))
            if score is None or error is None:
                missing.append(case_id)
                continue
            keep = np.isfinite(error) & np.isfinite(score)
            groups[case_id] = (error[keep], np.maximum(score[keep], 0.0))
        cal_ids = [c for c in calibrate if c in groups]
        eval_ids = [c for c in evaluate if c in groups]
        result: dict[str, Any] = {
            "missing_cases": missing,
            "calibration_cases_used": len(cal_ids),
            "evaluation_cases_used": len(eval_ids),
        }
        if not cal_ids or not eval_ids:
            result["status"] = "not_assessable"
            out[signal] = result
            continue
        for coverage in NOMINAL_COVERAGES:
            threshold = hcp.hierarchical_conformal_threshold(
                [hcp.ratio_nonconformity(*groups[c]) for c in cal_ids],
                nominal_coverage=coverage,
            )
            radii = [hcp.calibrated_radius(groups[c][1], threshold.threshold) for c in eval_ids]
            per_case, mean_cov = hcp.equal_group_coverage([groups[c][0] for c in eval_ids], radii)
            medians = [float(np.median(r)) for r in radii]
            result[f"{int(coverage * 100)}"] = {
                "threshold": threshold.threshold if threshold.is_finite else None,
                "finite": threshold.is_finite,
                "mean_case_coverage": mean_cov,
                "min_case_coverage": float(per_case.min()),
                "median_of_case_median_radius_mm": (
                    float(np.median(medians)) if threshold.is_finite else None
                ),
                "max_case_median_radius_mm": (
                    float(np.max(medians)) if threshold.is_finite else None
                ),
            }
        result["status"] = "complete"
        out[signal] = result
    return out


def analyse(
    records_dir: Path,
    cohorts: dict[str, tuple[str, ...]] | None = None,
    protocol: str = "docs/open_lung_landmark_protocol.md",
) -> dict[str, Any]:
    cohorts = COHORTS if cohorts is None else cohorts
    records: dict[str, dict[str, dict[str, Any]]] = {cohort: {} for cohort in cohorts}
    for path in sorted(records_dir.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record["cohort"] in records:
            records[record["cohort"]][record["case"]] = record

    summary: dict[str, Any] = {"protocol": protocol, "cohorts": {}}
    for cohort, expected in cohorts.items():
        readings = READINGS.get(cohort, ["primary"])
        cohort_out: dict[str, Any] = {
            "missing_records": [c for c in expected if c not in records[cohort]]
        }
        for reading_name in readings:
            cases: dict[str, dict[str, Any]] = {}
            context: dict[str, Any] = {}
            exclusions: dict[str, Any] = {}
            for case_id in expected:
                record = records[cohort].get(case_id)
                if record is None:
                    cases[case_id] = {"status": "missing_record"}
                    continue
                if record.get("status") != "complete":
                    cases[case_id] = {"status": record.get("status", "unknown")}
                    continue
                reading = record["readings"][reading_name]
                cases[case_id] = {"status": "complete", "signals": case_signals(reading)}
                context[case_id] = accuracy_context(reading)
                exclusions[case_id] = {
                    "landmarks_total": reading["landmarks_total"],
                    "landmarks_outside_grid": reading["landmarks_outside_grid"],
                }
            cohort_out[reading_name] = {
                "summary": open_lung.cohort_summary(cases, expected),
                "cases": cases,
                "accuracy_context": context,
                "exclusions": exclusions,
            }
        if cohort == "ldq":
            cohort_out["calibration"] = calibration(records[cohort], "primary")
        summary["cohorts"][cohort] = cohort_out
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("records", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--cohorts",
        type=Path,
        default=None,
        help="JSON file mapping cohort to its frozen case list (default: the lung cohorts)",
    )
    parser.add_argument("--protocol", default="docs/open_lung_landmark_protocol.md")
    args = parser.parse_args(argv)
    require_records(args.records)
    cohorts = None
    if args.cohorts is not None:
        raw = json.loads(args.cohorts.read_text(encoding="utf-8"))
        cohorts = {name: tuple(cases) for name, cases in raw.items()}
    summary = analyse(args.records, cohorts, args.protocol)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for cohort, data in summary["cohorts"].items():
        s = data["primary"]["summary"]
        print(
            f"OPEN_LUNG_SUMMARY cohort={cohort} status={s['status']} "
            f"assessable={s['assessable_cases']}/{s['expected_cases']} "
            f"median_rho={s.get('spread_median_rho')}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
