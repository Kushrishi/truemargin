# TrueMargin

**Does disagreement between image registrations show where a registration is wrong?**

[Study overview](https://kushrishi.com/research/truemargin) · [Technical report](docs/technical_report.md) · [Reproduction](docs/reproduction.md) · [Study records](research/README.md)

## In brief

**Question.** Deformable image registration gives no error bar. A common idea is to run several reasonable registrations and treat their disagreement (ensemble spread) as a local error estimate. TrueMargin tests whether that spread ranks real local error, whether it beats a simpler check, and whether it can be turned into a useful error radius in millimetres.

**Setup.** Prostate MRI from public TCIA collections. Each image is warped with a random B-spline deformation (mesh 4) with Gaussian noise (SD 0.03 in normalized intensity) added to the warped image only, so the true displacement is known everywhere. A nine-member SimpleITK B-spline ensemble (Mattes mutual information with 32, 50 or 64 bins, gradient tolerance 1e-4, 1e-5 or 1e-6, mesh 3, at most 15 iterations) then registers the pair. Spread, and three alternative signals, are each compared with the known error at 50 random locations per case. The alternatives are inverse-consistency error (ICE: map a point forward with the ensemble mean, back with the reverse ensemble mean, and measure how far it lands from where it started), image residual and Jacobian deviation.

**Key result: mostly negative.** In the ranking study (TCIA Prostate Fused-MRI-Pathology; 10 anatomies, 3 deformations each, 1,500 locations):

| Signal | Median anatomy-level Spearman correlation with known error |
| --- | ---: |
| Ensemble spread | 0.684 (95% bootstrap interval 0.305 to 0.828) |
| Inverse-consistency error | 0.720 |
| Image residual | 0.285 |
| Jacobian deviation | 0.169 |

- Spread carries real rank information and beats residual and Jacobian deviation, but it is **not better than ICE**: the paired bootstrap 95% interval for spread minus ICE is −0.090 to 0.074.
- 6 of 30 cases had a negative correlation.
- **39 of 1,500 locations** had low spread but high error (bottom quarter of spread, top quarter of error within their case), across 11 cases and 7 anatomies. ICE had 34 such locations among its 1,350 valid ones.
- A separate calibration study (NCI-ISBI 2013 prostate challenge data; 30 calibration and 30 evaluation anatomies) turned spread into an error radius. The bounds covered more errors than promised but were wide. At a 90% target, held-out coverage was 97.7% and 99.7% for the two MRI sources, with median radii of 3.9 and 4.4 mm and one anatomy at 70.7 mm. The 95% bounds were infinite.

The honest summary: a classical ensemble spread signal is informative in this synthetic setting, but it does not beat inverse-consistency error, it misses some large errors, and its calibrated radii are conservative and sometimes very wide. Nothing here has been tested on real landmarks or in a clinical task.

![Registration disagreement and known error, examples of low disagreement with high error, and the coverage and width of calibrated bounds](docs/figures/m4_m6_evidence.png)

## Post-hoc ranking metrics (not a new experiment)

Uncertainty work usually reports ranking curves as well as correlations, so `scripts/ranking_metrics.py` adds risk-coverage (AURC) and sparsification summaries. It is a **post-hoc analysis of outputs already saved in the repository**, chosen after all results were known. No registration was rerun and no saved record changed.

The per-location values from the ranking study above are not saved in the repository, so that study cannot be re-scored this way. The analysis instead uses the 60 saved anatomy records from the calibration study (a different prostate MRI dataset, one deformation per anatomy, 50 locations each). It compares spread and ICE on the 58 anatomies where ICE is available, with every anatomy weighted equally.

| Per-anatomy summary, 58 anatomies | Spread | ICE | Oracle |
| --- | ---: | ---: | ---: |
| Median within-anatomy Spearman | 0.167 | 0.157 | 1 |
| Median normalized AURC (0 = oracle, 1 = random) | 0.795 | 0.807 | 0 |
| Anatomies ranked worse than random | 21 | 19 | 0 |
| Mean error kept after removing the 25% most uncertain locations | 95.1% | 94.2% | 78.6% |
| Mean error kept after removing 50% | 92.0% | 91.7% | 61.9% |

ICE had the lower excess AURC in 30 anatomies and spread in 28. In these records, both signals rank errors only slightly better than chance within an anatomy, much more weakly than in the ranking study. The two studies use different data and designs, and this analysis does not explain the gap. Definitions are in the script docstring; the full output is [`results/m6_exploratory/ranking_metrics.json`](results/m6_exploratory/ranking_metrics.json). Numbers above are rounded from that file.

## Related work

Ensemble spread as a registration error signal is not new. TrueMargin's narrower question is whether a fixed, unsupervised spread signal, on its own, ranks known error better than a simple consistency check and gives useful calibrated radii.

- **Sokooti et al.** used the spread of registrations started from randomly perturbed B-spline initializations as one feature, alongside intensity features, in a regression forest trained to predict registration error. They validated it on lung CT landmarks. TrueMargin uses a hyperparameter ensemble, no learned model, and known synthetic error. H. Sokooti, G. Saygili, B. Glocker, B. P. F. Lelieveldt, M. Staring, "Accuracy Estimation for Medical Image Registration Using Regression Forests", MICCAI 2016, pp. 107–115, [doi:10.1007/978-3-319-46726-9_13](https://doi.org/10.1007/978-3-319-46726-9_13); and "Quantitative error prediction of medical image registration using regression forests", *Medical Image Analysis* 56:110–121, 2019, [doi:10.1016/j.media.2019.05.005](https://doi.org/10.1016/j.media.2019.05.005).
- **Eppenhof & Pluim** trained a CNN on synthetically deformed lung CT to predict registration error, then validated it against real landmark error on DIR-Lab, COPDgene, POPI and CREATIS. TrueMargin uses synthetic deformations only to evaluate an untrained signal, and has not yet done the real-landmark step. K. A. J. Eppenhof, J. P. W. Pluim, "Error estimation of deformable image registration of pulmonary CT scans using convolutional neural networks", *Journal of Medical Imaging* 5(2):024003, 2018, [doi:10.1117/1.JMI.5.2.024003](https://doi.org/10.1117/1.JMI.5.2.024003).
- **Luo et al.** argue that summary statistics of transformation uncertainty can be a misleading proxy for label uncertainty, and that using registration uncertainty does not always help. A follow-up found only a weak-to-moderate monotonic association between point-wise uncertainty and error for a probabilistic registration method. TrueMargin measures a classical ensemble against known displacement error rather than label uncertainty, and separates ranking from calibrated radius size. J. Luo et al., "On the Applicability of Registration Uncertainty", MICCAI 2019, pp. 410–419, [doi:10.1007/978-3-030-32245-8_46](https://doi.org/10.1007/978-3-030-32245-8_46); J. Luo et al., "Are Registration Uncertainty and Error Monotonically Associated?", MICCAI 2020, LNCS 12263, pp. 264–274, [arXiv:1908.07709](https://arxiv.org/abs/1908.07709).

More closely related work, including hyperparameter-ensemble, inverse-consistency and conformal registration studies, is in [research/RELATED_WORK.md](research/RELATED_WORK.md).

## Reproduce

Use Python 3.12 and a Git checkout. To check the saved results without images or registration:

```bash
python scripts/verify_m6_phase_a_result.py results/m6_phase_a
python scripts/verify_m6_phase_b_result.py results/m6_phase_b
python scripts/ranking_metrics.py . --check
```

The first two check the saved calibration and evaluation records against their hashes and summaries. The third recomputes the post-hoc ranking metrics and fails if they differ from the saved file.

To run the full test suite as CI does, install the OpenSlide system library ([setup](docs/reproduction.md)), then:

```bash
python -m pip install -e ".[realdata,dev]"
ruff check src tests scripts
black --check src tests scripts
mypy
pytest
```

Rerunning the registrations needs the TCIA source data described in the [reproduction guide](docs/reproduction.md) and [data notes](data/README.md).

## Detailed results

- [Ranking study and comparators](docs/hyperparameter_known_gt_result.md)
- [Where ranking fails](docs/m5_informativeness_characterization.md)
- [Calibrated bounds](docs/m6_phase_b_evaluation_result.md) and [why they are wide](docs/m6_failure_diagnostics.md)
- [Later calibration-only analysis](docs/m6_calibration_only_scale_validation.md)
- [Saved results](results/README.md)

File and record names use short study codes (for example `m4`, `m5`, `m6_phase_a`). The [research guide](research/README.md) explains them.

## External lung-CT study

**Open-data landmark study: done.** On two lung-CT landmark datasets that need no access request, under a [protocol](docs/open_lung_landmark_protocol.md) frozen before any landmark error was computed, the ensemble spread ranked real landmark error moderately: median within-case Spearman 0.32 (95% interval 0.09 to 0.45) on 30 Lung-DIR-QA cases and 0.48 (0.10 to 0.79) on 5 POPI cases. It beat displacement size but showed no established difference from inverse consistency, image residual or Jacobian deviation, and the frozen registration itself was coarse (median case error 7.4 mm on Lung-DIR-QA). See the [result](docs/open_lung_landmark_result.md).

**Stronger backbone: done.** A [second pre-registered study](docs/open_lung_elastix_protocol.md) swapped in published elastix lung settings (ElastixModelZoo Par0049) with a nine-member initial-offset ensemble. On the same landmarks it was much more accurate (median case error 3.3 mm against 7.2 mm on 29 paired Lung-DIR-QA cases; 1.4 mm against 6.8 mm on 5 POPI cases), and its spread ranked its own error better: median within-case Spearman 0.61 (0.56 to 0.70), positive in all 29 Lung-DIR-QA cases. It beat displacement size, Jacobian deviation and image residual there, with no established difference from inverse consistency. Two of the largest images ran out of runner memory and are not assessable. See the [result](docs/open_lung_elastix_result.md).

Earlier DIR-Lab work: unfinished. An image-only pilot on one DIR-Lab lung CT case saved two displacement fields that changed very little when the optimizer tolerance changed, but both runs hit the iteration limit, so convergence is uncertain. The landmark files have not been opened, so there is no landmark accuracy result. A later pilot record still has to be matched to its original files and software version. The [status record](research/STATE.md) and [protocol](docs/external_lung_validation_protocol.md) describe what was recovered and what is planned.

## Code and licensing

Analysis code is in `src/`, experiment and checking scripts in `scripts/`, tests in `tests/`.

Original project software and documentation are under the [MIT License](LICENSE). Third-party datasets, model weights, software and other materials keep their own licences and attribution requirements; the MIT licence does not relicense them.
