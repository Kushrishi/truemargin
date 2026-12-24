"""Frozen comparison for the seed-only and offset-only elastix ensembles.

Usage::

    python scripts/perturbation_source_compare.py --cases cases --out compare.json

Protocol: ``docs/perturbation_source_protocol.md``. Reads one record per case and arm
(``ldq_<case>_<arm>.json``) from ``perturbation_source_case.py``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import open_lung

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = ROOT / "results" / "open_lung_elastix" / "summary.json"
ARMS = ("planned", "seed_only", "offset_only")
SINGLE = ("seed_only", "offset_only")
MARGIN = 0.10
MAX_LOST = 3
BOOTSTRAP_SEED = 20261224
REPLICATES = 10_000
NO_DISAGREEMENT_MM = 0.01
REPRODUCTION_TOLERANCE_MM = 0.05
EXPECTED_JOBS = 29 * len(ARMS)


def frozen_cases() -> list[str]:
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    cases = summary["cohorts"]["ldq"]["primary"]["cases"]
    return sorted(c for c, v in cases.items() if v.get("status") == "complete")


def _array(values: list[Any]) -> np.ndarray:
    return np.asarray([np.nan if v is None else v for v in values], dtype=np.float64)


def spearman(signal: np.ndarray, target: np.ndarray) -> float:
    """Within-case Spearman; a constant signal ranks nothing and counts as 0."""
    keep = np.isfinite(signal) & np.isfinite(target)
    rho = open_lung.case_metrics(target[keep], signal[keep])["rho"]
    return 0.0 if rho is None else float(rho)


def verdict(low: float, high: float, margin: float = MARGIN) -> str:
    """Wording fixed in the protocol, from the 97.5% interval of rho(arm) - rho(planned)."""
    if low > 0:
        return "ranks_better"
    if low > -margin:
        return "ranks_about_as_well"
    if high < -margin:
        return "ranks_worse"
    return "not_established"


def interval(values: np.ndarray, level: float) -> list[float]:
    """Percentile case-bootstrap interval of the median (same draws for every level)."""
    array = np.asarray(values, dtype=np.float64)
    if array.ndim != 1 or array.size == 0 or not np.isfinite(array).all():
        raise ValueError("bootstrap input must be a finite non-empty vector")
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    medians = np.median(rng.choice(array, size=(REPLICATES, array.size), replace=True), axis=1)
    tail = (1.0 - level) / 2.0
    low, high = np.quantile(medians, [tail, 1.0 - tail])
    return [float(low), float(high)]


def case_values(records: dict[str, dict[str, Any]]) -> dict[str, Any]:
    values = {arm: records[arm]["readings"]["primary"] for arm in ARMS}
    target = _array(values["planned"]["error_mm"])
    spread = {arm: _array(values[arm]["spread_mm"]) for arm in ARMS}
    for arm in ARMS:
        if spread[arm].shape != target.shape:
            raise ValueError(f"{arm} landmark count differs from planned")
    rho = {arm: spearman(spread[arm], target) for arm in ARMS}
    own = {arm: spearman(spread[arm], _array(values[arm]["error_mm"])) for arm in ARMS}
    return {
        "rho_common_target": rho,
        "rho_own_error": own,
        "d_seed": rho["seed_only"] - rho["planned"],
        "d_offset": rho["offset_only"] - rho["planned"],
        "d_seed_own": own["seed_only"] - own["planned"],
        "d_offset_own": own["offset_only"] - own["planned"],
        "median_spread_mm": {arm: float(np.nanmedian(spread[arm])) for arm in ARMS},
        "spread_vs_planned_rho": {arm: spearman(spread[arm], spread["planned"]) for arm in SINGLE},
        "median_error_mm": {
            arm: float(np.nanmedian(_array(values[arm]["error_mm"]))) for arm in ARMS
        },
    }


def compare(cases_dir: Path, cases: list[str] | None = None) -> dict[str, Any]:
    cases = frozen_cases() if cases is None else cases
    per_case: dict[str, Any] = {}
    lost: dict[str, list[str]] = {}
    reproduction: dict[str, Any] = {}
    for case in cases:
        records: dict[str, dict[str, Any]] = {}
        missing = []
        for arm in ARMS:
            path = cases_dir / f"ldq_{case}_{arm}.json"
            if not path.exists():
                missing.append(f"{arm}:no_record")
                continue
            rec = json.loads(path.read_text(encoding="utf-8"))
            if rec.get("status") != "complete":
                missing.append(f"{arm}:incomplete")
                continue
            records[arm] = rec
        if "planned" in records and "reproduction" in records["planned"]:
            reproduction[case] = records["planned"]["reproduction"]
        if missing:
            lost[case] = missing
            continue
        per_case[case] = case_values(records)
    out: dict[str, Any] = {
        "protocol": "docs/perturbation_source_protocol.md",
        "evidence": "development (Lung-DIR-QA landmarks used before), elastix only, forward",
        "cases_planned": len(cases),
        "cases_analysed": len(per_case),
        "cases_lost": lost,
        "margin": MARGIN,
        "bootstrap": {"seed": BOOTSTRAP_SEED, "replicates": REPLICATES},
        "per_case": per_case,
        "reproduction_of_saved_ensemble": reproduction,
        "reproduction_summary": reproduction_summary(reproduction),
    }
    if out["reproduction_summary"]["reproduced"] is False and reproduction:
        out["reproduction_note"] = (
            "Rerun planned arm differs from the saved ensemble beyond tolerance: the "
            "comparison uses the rerun; report its median rho beside the saved 0.61 and "
            "raise it for the main lung result."
        )
    if len(lost) > MAX_LOST:
        out["primary"] = {arm: {"verdict": "not_established_cases_lost"} for arm in SINGLE}
        out["overall"] = "not_established"
        return out
    names = sorted(per_case)
    primary: dict[str, Any] = {}
    sensitivity: dict[str, Any] = {}
    for arm, key in (("seed_only", "d_seed"), ("offset_only", "d_offset")):
        primary[arm] = _difference(np.asarray([per_case[c][key] for c in names]))
        sensitivity[arm] = _difference(np.asarray([per_case[c][key + "_own"] for c in names]))
    out["primary"] = primary
    out["sensitivity_own_error"] = sensitivity
    gap = np.asarray([per_case[c]["d_seed"] - per_case[c]["d_offset"] for c in names])
    out["secondary"] = {
        "median_rho": {
            arm: float(np.median([per_case[c]["rho_common_target"][arm] for c in names]))
            for arm in ARMS
        },
        "median_rho_own_error": {
            arm: float(np.median([per_case[c]["rho_own_error"][arm] for c in names]))
            for arm in ARMS
        },
        "seed_minus_offset": {
            "median": float(np.median(gap)),
            "interval_95": interval(gap, 0.95),
        },
        "median_spread_mm": {
            arm: float(np.median([per_case[c]["median_spread_mm"][arm] for c in names]))
            for arm in ARMS
        },
        "median_spread_vs_planned_rho": {
            arm: float(np.median([per_case[c]["spread_vs_planned_rho"][arm] for c in names]))
            for arm in SINGLE
        },
    }
    out["no_disagreement_flag"] = {
        arm: out["secondary"]["median_spread_mm"][arm] < NO_DISAGREEMENT_MM for arm in SINGLE
    }
    agree = all(primary[a]["verdict"] == sensitivity[a]["verdict"] for a in SINGLE)
    out["primary_and_sensitivity_agree"] = agree
    out["overall"] = (
        overall(primary["seed_only"]["verdict"], primary["offset_only"]["verdict"])
        if agree
        else "targets_disagree_no_mechanism_claim"
    )
    return out


def _difference(d: np.ndarray) -> dict[str, Any]:
    ci975 = interval(d, 0.975)
    return {
        "median_difference": float(np.median(d)),
        "interval_97_5": ci975,
        "interval_95": interval(d, 0.95),
        "cases_arm_higher": int(np.sum(d > 0)),
        "verdict": verdict(*ci975),
    }


def reproduction_summary(per_case: dict[str, Any]) -> dict[str, Any]:
    """Planned rerun against the saved ensemble, with the round-trip tolerance."""
    gaps = {c: v.get("max_member_mean_displacement_gap_mm") for c, v in per_case.items()}
    failed = sorted(c for c, g in gaps.items() if g is None or not g <= REPRODUCTION_TOLERANCE_MM)
    finite = [g for g in gaps.values() if g is not None and np.isfinite(g)]
    return {
        "tolerance_mm": REPRODUCTION_TOLERANCE_MM,
        "cases_checked": len(gaps),
        "cases_outside_tolerance": failed,
        "largest_gap_mm": float(max(finite)) if finite else None,
        "reproduced": bool(gaps) and not failed,
    }


def overall(seed: str, offset: str) -> str:
    """Which paper sentence applies (protocol, 'What the paper will say')."""
    good = {"ranks_about_as_well", "ranks_better"}
    if seed in good and offset in good:
        return "neither_alone_shown_worse"
    if seed in good and offset == "ranks_worse":
        return "mainly_seed"
    if offset in good and seed == "ranks_worse":
        return "mainly_offset"
    if seed in good:
        return "seed_about_as_well_offset_not_established"
    if offset in good:
        return "offset_about_as_well_seed_not_established"
    if seed == "ranks_worse" and offset == "ranks_worse":
        return "each_alone_ranks_worse"
    return "not_established"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--final",
        action="store_true",
        help="last attempt: compare even if some jobs left no record (they count as lost)",
    )
    args = parser.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} exists; a frozen comparison is never overwritten")
    records = len(list(args.cases.glob("ldq_case*_*.json")))
    if records < EXPECTED_JOBS and not args.final:
        raise SystemExit(
            f"{records} of {EXPECTED_JOBS} job records; rerun the missing jobs once first"
        )
    result = compare(args.cases)
    result["job_records"] = records
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"PERTURBATION_SOURCE overall={result['overall']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
