"""Does an error radius fitted on lung CT hold on abdomen and liver CT?

Usage::

    python scripts/abdomen_liver_transfer.py \\
        --lung results/open_lung_elastix/cases \\
        --target results/abdomen_liver_elastix/cases \\
        --out results/abdomen_liver_elastix/transfer.json

Pre-registered in ``docs/abdomen_liver_elastix_protocol.md`` (section "Error
radius transfer"). The radius is the frozen M6 construction: radius = signal x
threshold, with the threshold the equal-case conformal quantile of error/signal.

* Fit: every complete Lung-DIR-QA case of the elastix lung study, primary
  reading. Nothing from the abdomen or liver data is used to fit.
* Test: every complete abdomen case (primary reading) and every complete liver
  case (each pre-registered reading).
* Signals: ensemble spread, inverse consistency (ICE), displacement magnitude,
  and a constant signal (a fixed radius in mm), which is the baseline.
* Reported per test set and signal, at 90% and 95%: mean and minimum case
  coverage, a case bootstrap 95% interval for the mean (2000 resamples, seed
  20261215), and the median case radius.
* In-domain reference: the same construction fitted on odd case numbers of the
  test cohort and evaluated on even ones. It shows what calibrating on the
  target itself gives, next to the transfer result.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import hierarchical_conformal as hcp
from truemargin import open_abdomen
from truemargin.scripting import require_records

SIGNALS = {"spread": "spread_mm", "ice": "ice_mm", "displacement": "displacement_mm"}
ALL_SIGNALS = (*SIGNALS, "constant")
NOMINAL = (0.90, 0.95)
BOOTSTRAP = 2000
SEED = 20261215


def _array(values: list[Any] | None) -> np.ndarray | None:
    if values is None:
        return None
    return np.asarray([np.nan if v is None else float(v) for v in values], dtype=np.float64)


def case_groups(
    records: dict[str, dict[str, Any]], reading: str, signal: str
) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """Per case (errors, signal values); landmarks with either undefined are dropped."""
    groups: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for case, record in records.items():
        if record.get("status") != "complete" or reading not in record.get("readings", {}):
            continue
        values = record["readings"][reading]["values"]
        error = _array(values["error_mm"])
        assert error is not None
        if signal == "constant":
            score = np.ones_like(error)
        else:
            raw = _array(values.get(SIGNALS[signal]))
            if raw is None:
                continue
            score = np.abs(raw)
        keep = np.isfinite(error) & np.isfinite(score)
        if keep.sum() == 0:
            continue
        groups[case] = (error[keep], score[keep])
    return groups


def fit(groups: dict[str, tuple[np.ndarray, np.ndarray]], nominal: float) -> float:
    scores = [hcp.ratio_nonconformity(e, s) for e, s in groups.values()]
    return float(hcp.hierarchical_conformal_threshold(scores, nominal_coverage=nominal).threshold)


def evaluate(
    groups: dict[str, tuple[np.ndarray, np.ndarray]], threshold: float, rng: np.random.Generator
) -> dict[str, Any]:
    ids = sorted(groups, key=lambda c: (len(c), c))
    radii = [hcp.calibrated_radius(groups[c][1], threshold) for c in ids]
    per_case, mean = hcp.equal_group_coverage([groups[c][0] for c in ids], radii)
    draws = rng.integers(0, len(ids), size=(BOOTSTRAP, len(ids)))
    boot = per_case[draws].mean(axis=1)
    medians = [float(np.median(r)) for r in radii]
    return {
        "cases": len(ids),
        "landmarks": int(sum(len(groups[c][0]) for c in ids)),
        "mean_case_coverage": round(float(mean), 4),
        "mean_case_coverage_ci95": [
            round(float(np.quantile(boot, 0.025)), 4),
            round(float(np.quantile(boot, 0.975)), 4),
        ],
        "min_case_coverage": round(float(per_case.min()), 4),
        "median_case_radius_mm": (
            round(float(np.median(medians)), 3) if np.isfinite(threshold) else None
        ),
    }


def _load(directory: Path, cohort: str) -> dict[str, dict[str, Any]]:
    records = {}
    for path in sorted(directory.glob(f"{cohort}_*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        records[record["case"]] = record
    return records


def _odd_even(groups: dict[str, tuple[np.ndarray, np.ndarray]]) -> tuple[dict, dict]:
    odd = {c: g for c, g in groups.items() if open_abdomen.case_number(c) % 2 == 1}
    even = {c: g for c, g in groups.items() if open_abdomen.case_number(c) % 2 == 0}
    return odd, even


def analyse(lung_dir: Path, target_dir: Path) -> dict[str, Any]:
    lung = _load(lung_dir, "ldq")
    targets = {
        f"{cohort}_{reading}": (_load(target_dir, cohort), reading)
        for cohort, readings in open_abdomen.READINGS.items()
        for reading in readings
    }
    out: dict[str, Any] = {
        "protocol": "docs/abdomen_liver_elastix_protocol.md",
        "fit_cohort": "ldq (elastix lung study, primary reading)",
        "nominal": list(NOMINAL),
        "bootstrap": {"resamples": BOOTSTRAP, "seed": SEED},
        "fit": {},
        "transfer": {},
        "in_domain_reference": {},
    }
    for signal in ALL_SIGNALS:
        lung_groups = case_groups(lung, "primary", signal)
        out["fit"][signal] = {"cases": len(lung_groups)}
        if not lung_groups:
            continue
        thresholds = {nominal: fit(lung_groups, nominal) for nominal in NOMINAL}
        for nominal, threshold in thresholds.items():
            out["fit"][signal][f"threshold_{int(nominal * 100)}"] = threshold
        for name, (records, reading) in targets.items():
            groups = case_groups(records, reading, signal)
            block = out["transfer"].setdefault(name, {}).setdefault(signal, {})
            ref = out["in_domain_reference"].setdefault(name, {}).setdefault(signal, {})
            if not groups:
                block["status"] = "no_cases"
                continue
            odd, even = _odd_even(groups)
            for nominal, threshold in thresholds.items():
                key = str(int(nominal * 100))
                block[key] = evaluate(groups, threshold, np.random.default_rng(SEED))
                if odd and even:
                    ref[key] = evaluate(even, fit(odd, nominal), np.random.default_rng(SEED))
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--lung", type=Path, required=True)
    parser.add_argument("--target", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    require_records(args.lung, "ldq_*.json")
    require_records(args.target)
    result = analyse(args.lung, args.target)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for name, signals in result["transfer"].items():
        for signal, block in signals.items():
            if "90" in block:
                b = block["90"]
                print(
                    f"TRANSFER {name} {signal} cases={b['cases']} "
                    f"coverage90={b['mean_case_coverage']} {b['mean_case_coverage_ci95']} "
                    f"radius={b['median_case_radius_mm']}"
                )
    return 0


if __name__ == "__main__":
    sys.exit(main())
