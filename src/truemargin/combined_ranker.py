"""Spread plus round-trip (ICE) combined ranker (``docs/combined_ranker_protocol.md``).

On the DIR-Lab expert landmarks, ensemble spread and the round-trip check (ICE)
ranked error about equally well. They come from different failures (members
that disagree, and a forward map that the reverse map does not undo), so a
mix may rank better than either. The mix is a within-case rank average::

    score = w * rank(spread) / n + (1 - w) * rank(ICE) / n

Ranks are within one case, so the score needs no scale and transfers between
registrations and organs. ``w`` is chosen on the Lung-DIR-QA cases only, by the
median within-case Spearman rho over a 0.05 grid, and then frozen as ``WEIGHT``.
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np

GRID = tuple(round(0.05 * k, 2) for k in range(21))
WEIGHT = 0.4


def score(spread: np.ndarray, ice: np.ndarray, weight: float = WEIGHT) -> np.ndarray:
    """Within-case rank average; higher means larger expected error."""
    from scipy.stats import rankdata

    s = np.asarray(spread, dtype=np.float64)
    i = np.asarray(ice, dtype=np.float64)
    if s.shape != i.shape or s.ndim != 1 or s.size == 0:
        raise ValueError("spread and ICE must be matching non-empty vectors")
    if not (np.isfinite(s).all() and np.isfinite(i).all()):
        raise ValueError("spread and ICE must be finite")
    n = float(s.size)
    return weight * rankdata(s) / n + (1.0 - weight) * rankdata(i) / n


def case_rho(error: np.ndarray, values: np.ndarray) -> float:
    from scipy.stats import spearmanr

    return float(spearmanr(error, values)[0])


def fit_weight(cases: Sequence[tuple[np.ndarray, np.ndarray, np.ndarray]]) -> float:
    """Grid weight with the highest median within-case rho; ties go to the
    smaller weight. ``cases`` holds (error, spread, ICE) per case."""
    best, best_value = GRID[0], -np.inf
    for w in GRID:
        value = float(np.median([case_rho(e, score(s, i, w)) for e, s, i in cases]))
        if value > best_value + 1e-12:
            best, best_value = w, value
    return float(best)
