# API reference

These are the supported names. Import them from the package:

```python
import truemargin as tm
```

Other submodules serve the dated studies and may change between releases.

## Registration and the ensemble spread

::: truemargin.registration.baseline_bspline_registration

::: truemargin.ensemble.ensemble_uncertainty

::: truemargin.ensemble.perturbed_inputs

::: truemargin.ensemble.summarize_fields

## Error, coverage and calibration

::: truemargin.calibration.displacement_error

::: truemargin.calibration.coverage_radius

::: truemargin.calibration.empirical_coverage

::: truemargin.calibration.reliability_curve

::: truemargin.calibration.conformal_radius

::: truemargin.calibration.conformal_coverage

## Grouped conformal radius

Use these when points come from several patients and the radius must hold per patient, not per point.

::: truemargin.hierarchical_conformal.HCPThreshold

::: truemargin.hierarchical_conformal.hierarchical_conformal_threshold

::: truemargin.hierarchical_conformal.calibrated_radius

## Comparators and ranking

::: truemargin.comparators.inverse_consistency_scores

::: truemargin.comparators.rank_association

## Synthetic example

::: truemargin.demo.synthetic_pair

::: truemargin.demo.run_demo
