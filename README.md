# TrueMargin

[![CI](https://github.com/Kushrishi/truemargin/actions/workflows/ci.yml/badge.svg)](https://github.com/Kushrishi/truemargin/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12 to 3.14](https://img.shields.io/badge/python-3.12%20to%203.14-blue.svg)](pyproject.toml)

**When several ways of aligning two scans agree, is the alignment right?**

Image registration software aligns two medical scans but gives no error bar. TrueMargin tests a shortcut: run several different registrations and treat places where they disagree as where the alignment is probably wrong. Research software, not for clinical use.

[Study write-up](https://kushrishi.com/research/truemargin) · [How far to trust this](trust/README.md) · [Reproduce](docs/reproduction.md)

![A coronal CT slice of both lungs. 70 dots mark the measured error at landmarks near the slice, larger and more orange where the error is larger; blue shading marks where several alignments disagree; 2 squares mark where the error was large but the warning was low.](docs/assets/overview.png)

*One lung CT (Lung-DIR-QA case 24, a TCGA-LUSC scan, CC BY 3.0), picked by a set rule as the case with the middle result of the 29: dots are measured error at 70 landmarks, blue is the warning, squares are large errors it missed. The same picture leads the [write-up](https://kushrishi.com/research/truemargin).*

## Try it

One command, on Python 3.12 to 3.14:

```bash
python -m pip install "truemargin @ git+https://github.com/Kushrishi/truemargin"
truemargin demo     # a synthetic 2-D warp with a known answer, about 2 s
```

The demo registers a warped image with nine registration settings and reports how well the spread of the results ranks the true error, plus a calibrated 90% error radius. It shows how the pieces fit; it is not a study result. From a clone, `truemargin check` re-checks the saved results below, one OK or FAIL line each, and `truemargin trust` checks the [trust report](trust/README.md).

The [user guide](docs/guide/index.md) has a Python tutorial whose output is tested, the full command line and the API reference. `mkdocs serve` shows it as a site.

## Results

![Strip chart on a scale from −0.4 to 1, one dot per lung CT case. Three rows of 29 dots for Lung-DIR-QA: disagreement with the first registration has a median of 0.32. With a stronger registration it moves right to 0.61, with every case above zero. The round-trip check with the stronger registration sits at 0.67. Two rows of 9 dots for DIR-Lab expert landmarks: disagreement at 0.57 and the round-trip check at 0.45, every case above zero.](docs/assets/result-chart.png)

*Spearman correlation with landmark error within each case: [29 Lung-DIR-QA cases](docs/open_lung_elastix_result.md) and [9 DIR-Lab cases](docs/dirlab_elastix_result.md).*

| Question | Data | Result (95% interval) | Evidence |
| --- | --- | --- | --- |
| Does disagreement rank error when the true error is known? | Prostate MRI with a known synthetic warp, 30 anatomies | Median Spearman correlation 0.68 (0.30 to 0.83) | [result](docs/hyperparameter_known_gt_result.md) |
| Does it rank error on real landmarks with a good registration? | 29 Lung-DIR-QA lung CT pairs, published elastix settings | 0.61 (0.56 to 0.70), positive in all 29 | [result](docs/open_lung_elastix_result.md) |
| Does it beat a round-trip check from the same registrations? | The same 29 pairs | No difference established: −0.02 (−0.05 to 0.01) | [result](docs/open_lung_elastix_result.md) |
| Does it hold on expert landmarks from another centre? | DIR-Lab lung 4DCT, 9 cases, 2,700 landmarks | 0.57 (0.41 to 0.61), positive in all 9 | [result](docs/dirlab_elastix_result.md) |
| Does it hold on a new body region? | Abdominal-DIR-QA, 27 cases; Liver-DIR-QA, 37 cases | 0.67 (0.61 to 0.76) on abdomen; 0.46 (0.31 to 0.56) on liver | [result](docs/abdomen_liver_elastix_result.md) |

Ranking is not accuracy: disagreement says where errors are larger, not how large, and the error radius it gives is loose. All 14 studies, including the comparisons with Ruggieri et al. and Tian et al. and the tests that failed, are in [docs/results.md](docs/results.md). Every result with its limits is in the [trust report](trust/README.md).

## How it works

1. Register each scan pair nine times. Three backbones were tested: a SimpleITK B-spline run with nine combinations of similarity-metric bins and optimizer tolerance; published elastix lung settings with nine small random starting offsets; and the pretrained uniGradICON network with the same nine offsets.
2. Read five signals at each landmark. Disagreement (the spread of the nine results), the round-trip error (inverse consistency), the image residual, the Jacobian deviation and the size of the displacement.
3. Score each signal within each case. Rank landmarks by the signal and compare with the measured landmark error (Spearman correlation and the area under the risk-coverage curve), then report the median over cases with a case-bootstrap interval.
4. Turn a signal into an error bar or radius. Scale it on some patients, then check calibration, likelihood and coverage on others.
5. Check against a known answer. Before the lung studies, the same steps ran on prostate MRI warped by a known synthetic deformation, so the true error was known at every point.

## Reproduce

Python 3.12 or later. To check the saved results without downloading images or rerunning registrations:

```bash
python scripts/verify_m6_phase_a_result.py results/m6_phase_a
python scripts/verify_m6_phase_b_result.py results/m6_phase_b
python scripts/ranking_metrics.py . --check
python scripts/open_lung_report.py results/open_lung/summary.json --check --no-figure
python scripts/open_lung_tre_summary.py --check
python scripts/open_lung_learned_table.py results/open_lung_learned --check
python scripts/check_heldout_results.py   # held-out liver and abdomen, from the saved case records
```

To run the test suite as CI does, install the OpenSlide system library ([setup](docs/reproduction.md)), then:

```bash
python -m pip install -e ".[realdata,dev]"
pytest
```

Rerunning the registrations needs the public source data described in the [reproduction guide](docs/reproduction.md) and [data notes](data/README.md).

## Related work

Using registration disagreement as an error signal is not new. Sokooti et al. used it as one input to a learned error predictor ([MedIA 2019](https://doi.org/10.1016/j.media.2019.05.005)). Eppenhof and Pluim trained a network to predict lung registration error ([JMI 2018](https://doi.org/10.1117/1.JMI.5.2.024003)). In radiotherapy physics, consistency metrics (the distance discordance metric, inverse consistency, transitivity) were already scored against landmark error on thoracic 4DCT, including DIR-Lab, where Vickress et al. also sized a sphere around each landmark from each metric ([Phys. Med. Biol. 2017](https://doi.org/10.1088/1361-6560/aa8133); [Juan-Cruz et al., Phys. Med. Biol. 2021](https://doi.org/10.1088/1361-6560/abcd18)). Luo et al. showed that registration uncertainty and error are only weakly linked for a probabilistic method ([MICCAI 2020](https://arxiv.org/abs/1908.07709)). Two 2026 papers are closest: Ruggieri et al. fit a closed-form error bar across four CT landmark datasets and four engines ([Phys. Med. Biol. 2026](https://doi.org/10.1088/1361-6560/aec10c)), and Tian, Hu and Iglesias estimate uncertainty for pretrained registration networks from transformed inputs, scored against synthetic deformations and reference registrations ([NeurIPS 2026](https://arxiv.org/abs/2509.23355)). TrueMargin asks a narrower question: does a fixed, untrained disagreement signal beat a simple consistency check, and does it give useful error radii? More in [research/RELATED_WORK.md](research/RELATED_WORK.md).

## Repository layout

| Folder | Contents |
| --- | --- |
| `src/truemargin/` | Registration ensemble, signals and calibration code |
| `scripts/` | Study runners and result checkers |
| `tests/` | Unit and integration tests |
| `docs/` | Protocols, results and the technical report ([index](docs/README.md)); user guide in `docs/guide/` |
| `results/` | Saved result records with hashes |
| `research/` | Decision log, claims and related work |
| `.github/workflows/` | CI, plus one workflow per study run |

File names keep short study codes (`m4`, `m5`, `m6`) so existing links and checks still work; [research/README.md](research/README.md) explains them.

## How I work

I set the question for each project, fix the test plan and the held-out data in the repository before the main results are run, and decide what the results show, including when a method fails. AI tools were used to assist with software development and technical implementation, including code generation, debugging and refinement. I decide which changes are kept, and I am responsible for every result. Reporting each measurement with its uncertainty is a habit from my training in geomatics.

## Cite and license

Cite with [CITATION.cff](CITATION.cff). Code and documentation are under the [MIT License](LICENSE). Datasets, model weights and other third-party materials keep their own licences.

Questions, a bug, or used it in your own work? [Open an issue](https://github.com/Kushrishi/truemargin/issues/new/choose).
