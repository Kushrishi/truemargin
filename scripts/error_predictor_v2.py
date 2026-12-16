"""Error predictor v2: lung-trained, tested on abdomen and liver.

Usage::

    python scripts/error_predictor_v2.py develop results/open_lung_elastix/cases \\
        --out results/error_predictor_v2/development.json
    python scripts/error_predictor_v2.py transfer --lung results/open_lung_elastix/cases \\
        --target results/abdomen_liver_elastix/cases \\
        --out results/error_predictor_v2/abdomen_liver.json

The protocol is ``docs/error_predictor_v2_protocol.md``. Version 1
(``open_lung_learned_predictor.py``) is a regression forest on five raw
per-landmark signals. Version 2 keeps the forest and the target and changes
only the features: each signal on a log scale, its percentile within the case,
its distance from the case median (log scale), and the case medians
themselves. So the model sees both how unusual a landmark is within its own
scan and how hard the scan is overall.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np

from truemargin.scripting import require_records

SCRIPTS = Path(__file__).resolve().parent


def _v1() -> Any:
    spec = importlib.util.spec_from_file_location(
        "open_lung_learned_predictor", SCRIPTS / "open_lung_learned_predictor.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


V1 = _v1()
FEATURES = V1.FEATURES
SEED = 20261215
FOREST = V1.FOREST  # unchanged forest settings
TARGET_READINGS = {
    "abd": ("primary",),
    "liv": ("primary", "sensitivity_one_based", "sensitivity_z_one_based"),
}


def features_v2(raw: np.ndarray) -> np.ndarray:
    """(n, 5) raw signals of one case -> (n, 20) v2 features."""
    from scipy.stats import rankdata

    raw = np.asarray(raw, dtype=np.float64)
    logged = np.log1p(np.abs(raw))
    percentile = np.column_stack([rankdata(c) / len(c) for c in raw.T])
    median = np.median(logged, axis=0)
    return np.column_stack([logged, percentile, logged - median, np.tile(median, (len(raw), 1))])


def features_v1(raw: np.ndarray) -> np.ndarray:
    return np.asarray(raw, dtype=np.float64)


VERSIONS = {"v1": features_v1, "v2": features_v2}


def case_rows(record: dict[str, Any], reading: str = "primary"):
    if record.get("status") != "complete" or reading not in record.get("readings", {}):
        return None
    patched = {"status": "complete", "readings": {"primary": record["readings"][reading]}}
    return V1.case_rows(patched)


def lung_cases(lung_dir: Path) -> dict[tuple[str, str], tuple[np.ndarray, np.ndarray]]:
    out = {}
    for key, record in sorted(V1._records(lung_dir).items()):
        rows = case_rows(record)
        if rows is not None:
            out[key] = rows
    return out


def fit(cases: list[tuple[np.ndarray, np.ndarray]], version: str) -> Any:
    try:
        from sklearn.ensemble import RandomForestRegressor
    except ImportError as exc:
        raise ImportError(
            "scikit-learn is not installed. Install the predictor extra: "
            'pip install "truemargin[predictor]"'
        ) from exc

    x = np.vstack([VERSIONS[version](raw) for raw, _ in cases])
    y = np.concatenate([np.log1p(err) for _, err in cases])
    return RandomForestRegressor(random_state=SEED, n_jobs=-1, **FOREST).fit(x, y)


def _rho(score: np.ndarray, error: np.ndarray) -> float | None:
    from scipy.stats import spearmanr

    if np.ptp(score) == 0 or np.ptp(error) == 0:
        return None
    return float(spearmanr(score, error).statistic)


def score_case(models: dict[str, Any], constant: float, raw: np.ndarray, error: np.ndarray):
    out: dict[str, Any] = {"landmarks": int(len(error)), "mean_error_mm": float(np.mean(error))}
    for version, model in models.items():
        predicted = np.expm1(model.predict(VERSIONS[version](raw)))
        out[f"{version}_rho"] = _rho(predicted, error)
        out[f"{version}_mae_mm"] = float(np.mean(np.abs(predicted - error)))
    out["spread_rho"] = _rho(raw[:, 0], error)
    out["ice_rho"] = _rho(raw[:, 1], error)
    out["constant_mae_mm"] = float(np.mean(np.abs(constant - error)))
    return out


def summarise(per_case: dict[str, Any]) -> dict[str, Any]:
    keys = ("v2_rho", "v1_rho", "spread_rho", "ice_rho")
    usable = [c for c, v in per_case.items() if all(v.get(k) is not None for k in keys)]

    def diff(a: str, b: str) -> list[float]:
        return [per_case[c][a] - per_case[c][b] for c in usable]

    def med(k: str) -> float | None:
        return float(np.median([per_case[c][k] for c in usable])) if usable else None

    return {
        "evaluation_cases": len(usable),
        "not_assessable_case_ids": [c for c in per_case if c not in usable],
        **{f"median_{k}": med(k) for k in (*keys, "v2_mae_mm", "v1_mae_mm", "constant_mae_mm")},
        "v2_minus_spread_rho": V1._paired(diff("v2_rho", "spread_rho"), True),
        "v2_minus_ice_rho": V1._paired(diff("v2_rho", "ice_rho"), True),
        "v2_minus_v1_rho": V1._paired(diff("v2_rho", "v1_rho"), True),
        "v2_minus_constant_mae_mm": V1._paired(diff("v2_mae_mm", "constant_mae_mm"), False),
        "cases": per_case,
    }


def develop(lung_dir: Path) -> dict[str, Any]:
    """Five-fold case-grouped cross-validation on Lung-DIR-QA (development evidence only)."""
    data = lung_cases(lung_dir)
    ldq = [k for k in data if k[0] == "ldq"]
    per_case = {}
    for i in range(5):
        fold = ldq[i::5]
        train = [data[k] for k in data if k not in fold]
        models = {v: fit(train, v) for v in VERSIONS}
        constant = float(np.median(np.concatenate([e for _, e in train])))
        for key in fold:
            per_case[key[1]] = score_case(models, constant, *data[key])
    return {"design": "5-fold case-grouped CV, folds ldq[i::5]", "ldq": summarise(per_case)}


def transfer(lung_dir: Path, target_dir: Path) -> dict[str, Any]:
    data = lung_cases(lung_dir)
    train = list(data.values())
    models = {v: fit(train, v) for v in VERSIONS}
    constant = float(np.median(np.concatenate([e for _, e in train])))
    targets = V1._records(target_dir)
    out: dict[str, Any] = {
        "protocol": "docs/error_predictor_v2_protocol.md",
        "training_cases": [f"{c}:{k}" for c, k in data],
        "training_landmarks": int(sum(len(e) for _, e in train)),
        "constant_prediction_mm": constant,
        "cohorts": {},
    }
    for cohort, readings in TARGET_READINGS.items():
        for reading in readings:
            per_case = {}
            for (c, case), record in sorted(targets.items()):
                if c != cohort:
                    continue
                rows = case_rows(record, reading)
                if rows is not None:
                    per_case[case] = score_case(models, constant, *rows)
            out["cohorts"][f"{cohort}:{reading}"] = summarise(per_case)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="action", required=True)
    d = sub.add_parser("develop")
    d.add_argument("lung", type=Path)
    d.add_argument("--out", type=Path, required=True)
    t = sub.add_parser("transfer")
    t.add_argument("--lung", type=Path, required=True)
    t.add_argument("--target", type=Path, required=True)
    t.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    require_records(args.lung)
    if args.action == "transfer":
        require_records(args.target)
    result = develop(args.lung) if args.action == "develop" else transfer(args.lung, args.target)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
