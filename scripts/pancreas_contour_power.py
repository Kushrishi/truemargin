"""Power for the pancreatic contour protocol (simulated, made-up data only).

Primary rule: per-patient AUROC ~ Normal(mu, sd) clipped to [0, 1]; median with a
two-sided 97.5% percentile patient bootstrap. Order: Pass (lower > 0.5 and
median >= 0.6), Fail (upper < 0.6), else Inconclusive. Power is conditional on
every patient having a value.
Comparator rule: paired per-patient difference ~ Normal(delta, sd); "beats" if the
97.5% interval of the median difference is entirely above 0.
"""

import numpy as np

SEED, SIMS, B = 20261224, 1000, 2000


def interval(x, rng):
    meds = np.median(x[rng.integers(0, x.size, (B, x.size))], axis=1)
    return np.percentile(meds, [1.25, 98.75])


def primary(mu, sd, n, rng):
    out = {"pass": 0, "fail": 0, "inconclusive": 0}
    for _ in range(SIMS):
        x = np.clip(rng.normal(mu, sd, n), 0, 1)
        lo, hi = interval(x, rng)
        if lo > 0.5 and np.median(x) >= 0.6:
            out["pass"] += 1
        elif hi < 0.6:
            out["fail"] += 1
        else:
            out["inconclusive"] += 1
    return {k: round(v / SIMS, 3) for k, v in out.items()}


def comparator(delta, sd, n, rng):
    hits = sum(interval(rng.normal(delta, sd, n), rng)[0] > 0 for _ in range(SIMS))
    return round(hits / SIMS, 3)


if __name__ == "__main__":
    rng = np.random.default_rng(SEED)
    for n in (30, 20):
        for sd in (0.08, 0.12, 0.16):
            for mu in (0.5, 0.55, 0.6, 0.65, 0.7):
                print("primary", n, sd, mu, primary(mu, sd, n, rng))
    for sd in (0.08, 0.12):
        for delta in (0.03, 0.05, 0.08):
            print("comparator n=30", sd, delta, comparator(delta, sd, 30, rng))
