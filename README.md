# TrueMargin

**Image registration error and uncertainty**

I tested whether image registrations that agree with each other also place structures in the right location. Controlled deformations gave me a known displacement to compare with the estimated alignment. I compared disagreement across nine registration settings with the error from aligning forward and then back.

[Study overview](https://kushrishi.com/research/truemargin) · [Technical report](docs/technical_report.md) · [Reproduction](docs/reproduction.md) · [Study records](research/README.md)

![Registration disagreement and known error, examples of low disagreement with high error, and the coverage and width of calibrated bounds](docs/figures/m4_m6_evidence.png)

## Findings

**Ensemble spread** measures how much the nine alignments disagree at a location. **Inverse-consistency error** measures how far a location ends up from its starting point after a forward and backward alignment. A higher Spearman correlation means that a signal tends to rank larger errors higher.

Three synthetic deformations per anatomy produced 30 cases across ten anatomies. The 1,500 sampled locations are repeated measurements. The table summarizes correlations by anatomy.

| Signal | Median anatomy-level Spearman correlation with known error |
| --- | ---: |
| Ensemble spread | 0.6841 |
| Inverse-consistency error | 0.7203 |
| Image residual | 0.2851 |
| Jacobian deviation | 0.1689 |

Spread contained useful information, but did not show an advantage over inverse-consistency error. Six case-level correlations were negative. There were 39 high-error, low-spread observations across 11 cases and seven anatomies.

Calibration uses separate examples to set an error-bound radius. Coverage is the fraction of sampled errors within that radius; high coverage can still require an unhelpfully large radius. A separate study used 30 calibration and 30 evaluation anatomies. At nominal 90% coverage, observed mean anatomy-level coverage was 97.73% and 99.73% for the two sources, with median anatomy radii of 3.93 mm and 4.36 mm. One anatomy had a 70.69 mm median radius. The bounds were conservative, and the 95% thresholds were infinite under the finite-sample construction. Reverse-registration failures prevented the full-cohort calibrated comparison with inverse-consistency error.

In a later calibration-only analysis, results varied by data source. Clinical validity and generalization to external data remain untested.

## Check the saved results

From a checkout with Python 3.12:

```bash
python scripts/verify_m6_phase_a_result.py results/m6_phase_a
python scripts/verify_m6_phase_b_result.py results/m6_phase_b
```

These commands check the saved results without downloading images or rerunning registrations.

## Development

Use Python 3.12 and a Git checkout. The full test suite requires the imaging dependencies as well as the development tools. First install the OpenSlide system library using the [platform setup instructions](docs/reproduction.md), then run:

```bash
python -m pip install -e ".[realdata,dev]"
pytest
```

This matches the dependency groups used by CI. Full experiments also require the source data described in the reproduction guide.

## Detailed results

- [Known-error study and comparators](docs/hyperparameter_known_gt_result.md)
- [Failure analysis](docs/m5_informativeness_characterization.md)
- [Calibration results](docs/m6_phase_b_evaluation_result.md) and [failure diagnostics](docs/m6_failure_diagnostics.md)
- [Calibration-only analysis](docs/m6_calibration_only_scale_validation.md)
- [Saved results](results/README.md)

## External study

The external lung-CT study is unfinished. In the published Case7 image-only pilot, two saved displacement fields changed very little when the optimizer tolerance changed. Both runs reached the iteration limit, leaving convergence uncertain. The numerical landmarks remain unopened, so there is no landmark accuracy result.

A later pilot record still needs to be matched to the original files and the software revision that produced each field. The [study record](research/STATE.md) explains what has been recovered and what remains uncertain. The [protocol](docs/external_lung_validation_protocol.md) describes the planned landmark comparison.

## Code and licensing

Analysis code is in `src/`; experiment scripts are in `scripts/`; numerical tests are in `tests/`. Methods and study records are linked above.

Original project software and associated documentation are available under the [MIT License](LICENSE). Third-party datasets, model weights, software and other materials retain their own licences and attribution requirements; the MIT licence does not relicense them.
