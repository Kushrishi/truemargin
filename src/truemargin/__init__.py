"""TrueMargin: how far to trust a deformable image registration, point by point.

The package registers a scan pair several times, measures how much the results
disagree at each point, and checks whether that spread tracks the real error.

The names below are the supported public interface. Everything else lives in
submodules that serve the dated studies in ``docs/`` and may change between
releases. Submodules load on first use, so ``import truemargin`` stays fast.

Research software only; not a medical device.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any

__version__ = "0.1.0"

# Public name -> submodule that defines it.
_PUBLIC: dict[str, str] = {
    # Registration and the ensemble spread
    "baseline_bspline_registration": "truemargin.registration",
    "ensemble_uncertainty": "truemargin.ensemble",
    "perturbed_inputs": "truemargin.ensemble",
    "summarize_fields": "truemargin.ensemble",
    # Error, coverage and calibration
    "displacement_error": "truemargin.calibration",
    "coverage_radius": "truemargin.calibration",
    "empirical_coverage": "truemargin.calibration",
    "reliability_curve": "truemargin.calibration",
    "conformal_radius": "truemargin.calibration",
    "conformal_coverage": "truemargin.calibration",
    # Anatomy-aware (grouped) conformal radius
    "HCPThreshold": "truemargin.hierarchical_conformal",
    "hierarchical_conformal_threshold": "truemargin.hierarchical_conformal",
    "calibrated_radius": "truemargin.hierarchical_conformal",
    # Comparators and ranking
    "inverse_consistency_scores": "truemargin.comparators",
    "rank_association": "truemargin.comparators",
    # Synthetic example with a known answer
    "synthetic_pair": "truemargin.demo",
    "run_demo": "truemargin.demo",
}

__all__ = [
    "__version__",
    "baseline_bspline_registration",
    "ensemble_uncertainty",
    "perturbed_inputs",
    "summarize_fields",
    "displacement_error",
    "coverage_radius",
    "empirical_coverage",
    "reliability_curve",
    "conformal_radius",
    "conformal_coverage",
    "HCPThreshold",
    "hierarchical_conformal_threshold",
    "calibrated_radius",
    "inverse_consistency_scores",
    "rank_association",
    "synthetic_pair",
    "run_demo",
]


def __getattr__(name: str) -> Any:
    module = _PUBLIC.get(name)
    if module is None:
        raise AttributeError(f"module 'truemargin' has no attribute {name!r}")
    value = getattr(importlib.import_module(module), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))


if TYPE_CHECKING:  # pragma: no cover - for type checkers and editors only
    from truemargin.calibration import (
        conformal_coverage,
        conformal_radius,
        coverage_radius,
        displacement_error,
        empirical_coverage,
        reliability_curve,
    )
    from truemargin.comparators import inverse_consistency_scores, rank_association
    from truemargin.demo import run_demo, synthetic_pair
    from truemargin.ensemble import ensemble_uncertainty, perturbed_inputs, summarize_fields
    from truemargin.hierarchical_conformal import (
        HCPThreshold,
        calibrated_radius,
        hierarchical_conformal_threshold,
    )
    from truemargin.registration import baseline_bspline_registration
