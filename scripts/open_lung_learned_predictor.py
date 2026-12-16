"""Learned landmark-error predictor in the style of Sokooti et al., held-out cases.

Usage::

    python scripts/open_lung_learned_predictor.py results/open_lung_elastix/cases \\
        --out results/open_lung_learned/elastix.json

The protocol is ``docs/open_lung_learned_protocol.md``. Sokooti et al. (MICCAI
2016; MedIA 2019) predict registration error with a regression forest whose
features include an ensemble spread. Their trained model is not public, so this
script trains one of that kind on TrueMargin's own per-landmark features and
asks whether it ranks held-out landmark error better than the spread alone or
inverse consistency alone.

* Features (frozen): spread, inverse-consistency error, image residual,
  Jacobian deviation, displacement size. A landmark is used only if all five
  and its error are finite.
* Target: ``log1p(error_mm)``.
* Model (frozen): ``RandomForestRegressor(n_estimators=300, min_samples_leaf=20,
  max_features=0.5, random_state=20261214)``.
* Training cases: odd-numbered Lung-DIR-QA cases (primary reading). Evaluation
  cases: even-numbered Lung-DIR-QA cases and all POPI cases. No evaluation case
  is seen in training.
* Per evaluation case: Spearman rho of the prediction, the spread and ICE
  against error, on the same landmarks; mean absolute error in mm of the
  predicted error (``expm1``) and of a constant predictor (the training median
  error).
* Per cohort: median over cases of each, and paired median differences
  (learned minus spread, learned minus ICE, learned MAE minus constant MAE) with
  the frozen case bootstrap; the verdict reads only the interval.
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

FEATURES = ("spread_mm", "ice_mm", "residual", "jacobian_deviation", "displacement_mm")
SEED = 20261214
FOREST = {"n_estimators": 300, "min_samples_leaf": 20, "max_features": 0.5}
TRAIN = tuple(f"case{i}" for i in range(1, 31, 2))
EVALUATE = {"ldq": tuple(f"case{i}" for i in range(2, 31, 2)), "popi": open_lung.POPI_CASES}


def _array(values: list[Any] | None) -> np.ndarray | None:
    if values is None:
        return None
    return np.asarray([np.nan if v is None else v for v in values], dtype=np.float64)


def case_rows(record: dict[str, Any]) -> tuple[np.ndarray, np.ndarray] | None:
    """Feature matrix and error for landmarks with every value finite."""
    if record.get("status") != "complete":
        return None
    values = record["readings"]["primary"]["values"]
    columns = [_array(values.get(name)) for name in FEATURES]
    error = _array(values["error_mm"])
    if error is None or any(c is None for c in columns):
        return None
    matrix = np.column_stack(columns)
    keep = np.isfinite(error) & np.isfinite(matrix).all(axis=1)
    if int(keep.sum()) < 4:
        return None
    return matrix[keep], error[keep]


def _records(directory: Path) -> dict[tuple[str, str], dict[str, Any]]:
    out = {}
    for path in sorted(directory.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        out[(record["cohort"], record["case"])] = record
    return out


def _verdict(interval: list[float] | None, better_if_positive: bool) -> str:
    if interval is None:
        return "not_assessable"
    low, high = interval
    if better_if_positive:
        return (
            "learned_better"
            if low > 0
            else "learned_worse" if high < 0 else "no_established_difference"
        )
    return (
        "learned_better"
        if high < 0
        else "learned_worse" if low > 0 else "no_established_difference"
    )


def _paired(values: list[float], better_if_positive: bool) -> dict[str, Any]:
    if not values:
        return {"cases": 0, "verdict": "not_assessable"}
    interval = open_lung.bootstrap_median_interval(np.asarray(values))
    return {
        "cases": len(values),
        "median": float(np.median(values)),
        "median_95": interval,
        "learned_better_cases": int(
            sum((v > 0) if better_if_positive else (v < 0) for v in values)
        ),
        "verdict": _verdict(interval, better_if_positive),
    }


def evaluate(records_dir: Path) -> dict[str, Any]:
    from scipy.stats import spearmanr

    try:
        from sklearn.ensemble import RandomForestRegressor
    except ImportError as exc:
        raise ImportError(
            "scikit-learn is not installed. Install the predictor extra: "
            'pip install "truemargin[predictor]"'
        ) from exc

    records = _records(records_dir)
    train_x, train_y, train_used, train_missing = [], [], [], []
    for case in TRAIN:
        rows = case_rows(records.get(("ldq", case), {}))
        if rows is None:
            train_missing.append(case)
            continue
        train_x.append(rows[0])
        train_y.append(rows[1])
        train_used.append(case)
    if not train_x:
        raise RuntimeError("no usable training case: every odd Lung-DIR-QA record is missing")
    x = np.vstack(train_x)
    y = np.concatenate(train_y)
    model = RandomForestRegressor(random_state=SEED, n_jobs=-1, **FOREST)
    model.fit(x, np.log1p(y))
    constant = float(np.median(y))
    out: dict[str, Any] = {
        "features": list(FEATURES),
        "model": {"type": "RandomForestRegressor", "random_state": SEED, **FOREST},
        "training_cases": train_used,
        "training_cases_missing": train_missing,
        "training_landmarks": int(len(y)),
        "constant_prediction_mm": constant,
        "feature_importances": dict(
            zip(FEATURES, (float(v) for v in model.feature_importances_), strict=True)
        ),
        "cohorts": {},
    }
    for cohort, cases in EVALUATE.items():
        per_case: dict[str, Any] = {}
        missing = []
        for case in cases:
            rows = case_rows(records.get((cohort, case), {}))
            if rows is None:
                missing.append(case)
                continue
            features, error = rows
            predicted = np.expm1(model.predict(features))

            def rho(score: np.ndarray, error: np.ndarray = error) -> float | None:
                if np.ptp(score) == 0 or np.ptp(error) == 0:
                    return None
                return float(spearmanr(score, error).statistic)

            per_case[case] = {
                "landmarks": int(len(error)),
                "learned_rho": rho(predicted),
                "spread_rho": rho(features[:, 0]),
                "ice_rho": rho(features[:, 1]),
                "learned_mae_mm": float(np.mean(np.abs(predicted - error))),
                "constant_mae_mm": float(np.mean(np.abs(constant - error))),
                "mean_error_mm": float(np.mean(error)),
            }
        usable = [
            c
            for c, v in per_case.items()
            if None not in (v["learned_rho"], v["spread_rho"], v["ice_rho"])
        ]

        def median(
            key: str, per_case: dict[str, Any] = per_case, usable: list[str] = usable
        ) -> float | None:
            vals = [per_case[c][key] for c in usable]
            return float(np.median(vals)) if vals else None

        out["cohorts"][cohort] = {
            "evaluation_cases": len(usable),
            "not_assessable_case_ids": missing + [c for c in per_case if c not in usable],
            "median_learned_rho": median("learned_rho"),
            "median_spread_rho": median("spread_rho"),
            "median_ice_rho": median("ice_rho"),
            "median_learned_mae_mm": median("learned_mae_mm"),
            "median_constant_mae_mm": median("constant_mae_mm"),
            "learned_minus_spread_rho": _paired(
                [per_case[c]["learned_rho"] - per_case[c]["spread_rho"] for c in usable], True
            ),
            "learned_minus_ice_rho": _paired(
                [per_case[c]["learned_rho"] - per_case[c]["ice_rho"] for c in usable], True
            ),
            "learned_minus_constant_mae_mm": _paired(
                [per_case[c]["learned_mae_mm"] - per_case[c]["constant_mae_mm"] for c in usable],
                False,
            ),
            "cases": per_case,
        }
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("records", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    require_records(args.records)
    result = evaluate(args.records)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for cohort, part in result["cohorts"].items():
        print(
            f"OPEN_LUNG_LEARNED cohort={cohort} cases={part['evaluation_cases']} "
            f"vs_spread={part['learned_minus_spread_rho']['verdict']} "
            f"vs_ice={part['learned_minus_ice_rho']['verdict']} "
            f"mae={part['learned_minus_constant_mae_mm']['verdict']}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
