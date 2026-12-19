"""Power check for the BraTS-Reg equal-cost test, written before any BraTS-Reg file is read.

Usage::

    python scripts/bratsreg_power.py --out results/bratsreg_equal_cost/power.json

The protocol is ``docs/bratsreg_equal_cost_protocol.md``. Nothing here reads
BraTS-Reg data. Each simulated case draws a landmark count, then for each
landmark a latent error and two signals from a trivariate normal. The
first signal's correlation with the error is set so that its within-case
Spearman rho is ``BASE_RHO``; the second's is set so that its rho is
``BASE_RHO + delta_case``, where ``delta_case ~ N(delta, TAU)`` is the true
per-case gain. ``c`` is the correlation between the two signals. The frozen
analysis is then applied: per-case Spearman rho difference, median over
cases, case-bootstrap percentile 95% interval. Power is the share of
simulated studies whose interval lies above zero.

The landmark counts are unknown before the files are read; the challenge
paper gives 6 to 50 per pair, so three settings are run: uniform 6 to 50,
fixed 10, fixed 25. Bootstrap replicates are reduced to 1,000 for speed
(the test itself uses 10,000).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

CASES = 140
BASE_RHO = 0.50
TAU = 0.05
DELTAS = (0.0, 0.02, 0.035, 0.045, 0.06, 0.08)
SIGNAL_CORRELATIONS = (0.5, 0.7, 0.85)
LANDMARK_SETTINGS = ("uniform_6_50", "fixed_10", "fixed_25")
SIMULATIONS = 1_000
BOOTSTRAP = 1_000
SEED = 20261219


def pearson_for_spearman(rho_s: np.ndarray) -> np.ndarray:
    """Pearson r of a bivariate normal whose Spearman rho is ``rho_s``."""
    return 2.0 * np.sin(np.pi * np.clip(rho_s, -0.99, 0.99) / 6.0)


def _ranks(x: np.ndarray) -> np.ndarray:
    return np.argsort(np.argsort(x, axis=-1), axis=-1).astype(np.float64)


def _spearman(a: np.ndarray, b: np.ndarray) -> float:
    ra, rb = _ranks(a), _ranks(b)
    ra -= ra.mean()
    rb -= rb.mean()
    denom = np.sqrt((ra * ra).sum() * (rb * rb).sum())
    return float((ra * rb).sum() / denom) if denom > 0 else 0.0


def _landmarks(setting: str, rng: np.random.Generator) -> int:
    if setting == "uniform_6_50":
        return int(rng.integers(6, 51))
    return int(setting.split("_")[1])


def simulate_study(delta: float, c: float, setting: str, rng: np.random.Generator) -> np.ndarray:
    diffs = np.empty(CASES)
    r1 = float(pearson_for_spearman(np.asarray(BASE_RHO)))
    for i in range(CASES):
        n = _landmarks(setting, rng)
        r2 = float(pearson_for_spearman(np.asarray(BASE_RHO + rng.normal(delta, TAU))))
        cov = np.array([[1.0, r1, r2], [r1, 1.0, c], [r2, c, 1.0]])
        # Nearest valid covariance if the draw is not positive definite.
        w, v = np.linalg.eigh(cov)
        cov = (v * np.clip(w, 1e-6, None)) @ v.T
        x = rng.multivariate_normal(np.zeros(3), cov, size=n)
        diffs[i] = _spearman(x[:, 2], x[:, 0]) - _spearman(x[:, 1], x[:, 0])
    return diffs


def interval(diffs: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    idx = rng.integers(0, diffs.size, size=(BOOTSTRAP, diffs.size))
    medians = np.median(diffs[idx], axis=1)
    low, high = np.quantile(medians, [0.025, 0.975])
    return float(low), float(high)


def run_row(job: tuple[int, str, float, float, int]) -> dict:
    """One table row; its own seeded stream, so rows can run in parallel."""
    index, setting, c, delta, simulations = job
    rng = np.random.default_rng([SEED, index])
    above = below = 0
    widths = []
    for _ in range(simulations):
        low, high = interval(simulate_study(delta, c, setting, rng), rng)
        above += low > 0
        below += high < 0
        widths.append(high - low)
    return {
        "landmarks": setting,
        "signal_correlation": c,
        "true_median_gain": delta,
        "share_interval_above_zero": above / simulations,
        "share_interval_below_zero": below / simulations,
        "median_interval_width": float(np.median(widths)),
    }


def main() -> None:
    from multiprocessing import Pool

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--simulations", type=int, default=SIMULATIONS)
    parser.add_argument("--processes", type=int, default=None)
    args = parser.parse_args()
    jobs = [
        (i, setting, c, delta, args.simulations)
        for i, (setting, c, delta) in enumerate(
            (s, c, d)
            for s in LANDMARK_SETTINGS
            for c in SIGNAL_CORRELATIONS
            for d in DELTAS
        )
    ]
    with Pool(args.processes) as pool:
        rows = pool.map(run_row, jobs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "protocol": "docs/bratsreg_equal_cost_protocol.md",
                "reads_bratsreg_data": False,
                "cases": CASES,
                "base_rho": BASE_RHO,
                "between_case_sd_of_gain": TAU,
                "simulations": args.simulations,
                "bootstrap_replicates": BOOTSTRAP,
                "seed": SEED,
                "rows": rows,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
