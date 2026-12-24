# TrueMargin

[![CI](https://github.com/Kushrishi/truemargin/actions/workflows/ci.yml/badge.svg)](https://github.com/Kushrishi/truemargin/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.12 to 3.14](https://img.shields.io/badge/python-3.12%20to%203.14-blue.svg)](pyproject.toml)

**When several ways of aligning two scans agree, is the alignment right?**

Image registration software aligns two medical scans but gives no error bar. TrueMargin tests a shortcut: run several different registrations and treat places where they disagree as where the alignment is probably wrong. Research software, not for clinical use.

[Study write-up](https://kushrishi.com/research/truemargin) · [How far to trust this](trust/README.md) · [Reproduce](docs/reproduction.md)

![Strip chart with three rows of 29 dots, one dot per lung CT case, on a scale from −0.4 to 1. Disagreement with the first registration has a median of 0.32. With a stronger registration it moves right to 0.61, with every case above zero. The round-trip check with the stronger registration sits at 0.67.](docs/assets/overview.png)

*How well each sign ranked landmark error within one lung CT case (Spearman correlation), 29 Lung-DIR-QA cases. [Result](docs/open_lung_elastix_result.md).*

## Results

| Study | Data | Finding |
| --- | --- | --- |
| Does disagreement rank error? | Prostate MRI with a known synthetic deformation; 30 cases, 1,500 locations | Yes, moderately: median Spearman correlation 0.68 (95% interval 0.30 to 0.83). A round-trip check (inverse consistency: map a point there and back, using the mean of the same nine registrations run in each direction) scored 0.72; no difference was shown (−0.09 to 0.07). 39 locations had low disagreement but high error. |
| Can it give an error radius? | Prostate MRI; 30 calibration and 30 held-out anatomies | Only a loose one. At a 90% target the held-out bounds covered 97.7% of errors in Prostate-3T and 99.7% in Prostate-Diagnosis, with median radii of 3.9 and 4.4 mm, and one anatomy at 70.7 mm. |
| Does it hold on real landmarks? | Lung CT: 30 Lung-DIR-QA and 5 POPI cases, 38,362 landmarks | Moderately: median 0.32 (0.09 to 0.45) and 0.48 (0.10 to 0.79). No established difference from inverse consistency. The registration itself was coarse (median 7.4 mm error on Lung-DIR-QA, 7.2 mm on the 29 cases elastix also completed). |
| With a stronger registration? | Same lung landmarks, published elastix lung settings; 29 Lung-DIR-QA and 5 POPI cases | Registration error fell (median 3.3 mm against 7.2 mm on Lung-DIR-QA; 1.4 mm against 6.8 mm on POPI), and disagreement ranked error better: median 0.61 (0.56 to 0.70), positive in all 29 Lung-DIR-QA cases. Still no established difference from inverse consistency. |
| On landmarks placed by experts elsewhere? | DIR-Lab lung 4DCT, 9 cases (case 7 excluded in advance), 2,700 expert landmarks, elastix settings unchanged; fixed in advance, images and coordinates not published | Yes: median 0.57 (0.41 to 0.61), positive in all 9 cases. Still no better than inverse consistency (0.45; difference not established), 31 blind spots in 8 cases, and the lung-fitted 90% radius over-covers (95.6%). The learned parts showed no gain. [Result](docs/dirlab_elastix_result.md) |
| Does combining two signals rank error better? | A score mixing disagreement and inverse consistency, weight fixed on Lung-DIR-QA, tested on DIR-Lab COPDgene ([Castillo et al. 2013](https://doi.org/10.1088/0031-9155/58/9/2861)), 10 cases, 3,000 expert landmarks; fixed in advance, images and coordinates not published | Better than inverse consistency alone: +0.088 (0.019 to 0.114), better in 8 of 10 cases (sign test p = 0.11). Not better than disagreement alone (−0.002, −0.12 to 0.11). The registration was poor on these cases (mean error 11.5 mm, from 23.4 mm). [Result](docs/combined_ranker_result.md) |
| Does that hold on a second fresh set? | Same score, tested on Lung250M-4B ([Falta et al. 2023](https://github.com/multimodallearning/Lung250M-4B)), 15 breath-hold pairs with manual landmarks, elastix setting fixed on training pairs; fixed in advance | No. Not better than disagreement alone (−0.008, −0.020 to 0.033), and the gain over inverse consistency did not repeat (+0.031, −0.008 to 0.051). Mean error 2.9 mm. Adding the round trip, which doubles the registrations, was not shown to add to disagreement alone. [Result](docs/lung250_result.md) |
| With an AI registration and a trained error model? | Same lung landmarks; the pretrained uniGradICON network, all 30 Lung-DIR-QA and 6 POPI cases | The network was about as accurate as elastix on Lung-DIR-QA (median 2.5 mm) and its disagreement ranked error best so far: median 0.66 (0.62 to 0.72), and better than inverse consistency (difference 0.15, 0.08 to 0.18). A random forest combining all signals, tested on held-out cases, beat both single signals with elastix (by about 0.05) but not disagreement with uniGradICON. |
| Is it a usable error bar, scored like the newest published method? | Same lung results, scored with the metrics of [Ruggieri et al. 2026](https://doi.org/10.1088/1361-6560/aec10c); exploratory | Yes, better than a constant error bar on held-out likelihood in 19 of 21 (elastix) and 23 of 27 (uniGradICON) Lung-DIR-QA cases, with calibration error 0.97 and 0.86 mm. A constant error bar also lands in that paper's reported calibration range (1.26 and 1.31 mm), so likelihood and ranking, not calibration error alone, are what separate them. [Result](docs/open_lung_calibration_result.md) |
| How does it rank against that error bar on the same cases? | Their error bar reimplemented from their code and run on our 98 elastix lung, POPI, abdomen and liver cases, same calibration and metric; fixed in advance | Second. On lung the two are not separable (calibration error 0.66 against 0.35 mm, difference not established), and theirs is lower on abdomen and liver. A constant error bar beats both on lung. Disagreement ranked the worse landmarks within each case better, a use their paper does not claim (0.62 against 0.21 on lung; descriptive, the plan set no test for ranking). [Result](docs/ruggieri_head_to_head_result.md) |
| How wide is each error bar at the same coverage? | Same 29 Lung-DIR-QA cases and stored error bars, each scaled to cover 90% of landmark errors; fixed in advance; re-used data, exploratory | Disagreement needed narrower radii: 0.64 of a constant's width (0.48 to 0.78) and 0.70 of their error bar's (0.53 to 0.83), median 9.7 mm against 15.3 and 14.3. On 5 POPI cases the order differed. Abdomen and liver wait for the abdomen registration study. [Result](docs/radius_width_result.md) |
| How does it rank against the newest network method? | The two transformed-input methods of Tian, Hu and Iglesias 2026 on uniGradICON, 50 members each, 30 Lung-DIR-QA cases; fixed in advance | Second of three. Their translation version ranks error a little better (+0.035, 0.027 to 0.044); their B-spline version does not, and it made the registration less accurate. [Result](docs/open_lung_equivariance_result.md). With 50 members each on 70 abdomen and liver cases, no difference was shown between their range and ours (+0.014, -0.007 to 0.027); as shipped, theirs still ranks better (+0.028, 0.003 to 0.042). [Result](docs/size_matched_equivariance_result.md). At equal cost (nine registrations each) on 140 BraTS-Reg brain MRI pairs with expert landmarks, no difference was shown (+0.057, 0.000 to 0.143; few landmarks per pair, so a weak test). [Result](docs/bratsreg_equal_cost_result.md) A follow-up on 72 AFIDs brain scans did not settle whether adding our round-trip check to their method helps: the network failed to register one of the two cohorts. [Result](docs/afids_round_trip_result.md) |
| On a new body region? | Abdominal-DIR-QA (27 cases) and Liver-DIR-QA (37 cases), elastix lung settings unchanged; fixed in advance | Yes: median 0.67 (0.61 to 0.76) on abdomen, positive in 25 of 27 cases, and 0.46 (0.31 to 0.56) on liver under all three landmark readings. Again no established difference from inverse consistency. An error model trained only on lung beat disagreement on both organs (+0.05 and +0.12). The lung-fitted 90% radius covered 79% on abdomen (did not transfer) and 90% on liver. The lung settings aligned abdomen poorly (median 11.9 mm error), so these are hard cases. |
| With better registrations, on held-out cases? | Settings chosen on separate tuning cases; held-out 21 liver cases (elastix, liver mask) and 15 abdomen cases (ConvexAdam, after elastix failed its gate); fixed in advance | Yes: median 0.66 (97.5% interval 0.46 to 0.77) on liver, positive in 20 of 21, and 0.63 (0.49 to 0.78) on abdomen, positive in 14 of 15. Registrations were good (3 mm or less) in only 11 of 21 and 5 of 15 cases. Twelve abdomen cases are the same scan pairs as liver cases, so not independent. Resampling with no shift ranked abdomen error almost as well (0.56). The combined score was not shown better than disagreement alone, and the lung-fitted 90% radius covered 77% and 70%. The abdomen work is closed. [Liver](docs/abdomen_good_step2_result.md), [abdomen](docs/abdomen_heldout_result.md) |

Registration disagreement carries real information about where an alignment is wrong, and with the two stronger registrations it ranked error better than with the coarse first one. A round-trip check built from the same nine registrations run in each direction (18 runs in all) scored about the same in most studies; the exception was the AI registration. A single forward and reverse pair (two registrations) was later tested on the same 29 Lung-DIR-QA cases, so this is development evidence, not a fresh test. It ranked its own alignment's error within a pre-set margin of 0.10 of nine-member disagreement (+0.007, -0.015 to 0.032). That alignment was less accurate (3.59 against 3.32 mm) and had more blind spots, and the pair ranked the ensemble's error worse than the averaged round trip, so it does not replace the ensemble's own check ([result](docs/round_trip_pair_result.md)). Disagreement still misses some large errors. Its error radii also fall short in the worst cases: at a 90% target, one held-out lung case had 80% coverage with the AI registration. None of this has been tested in a clinical task.

Each study's protocol was frozen before its outcome was computed. Details: [ranking](docs/hyperparameter_known_gt_result.md), [where it fails](docs/m5_informativeness_characterization.md), [error radii](docs/m6_phase_b_evaluation_result.md) and [why they are wide](docs/m6_failure_diagnostics.md), [lung landmarks](docs/open_lung_landmark_result.md), and a [post-hoc ranking analysis](docs/post_hoc_ranking_metrics.md).

The stronger-registration study has its own [protocol](docs/open_lung_elastix_protocol.md) and [result](docs/open_lung_elastix_result.md); its two largest images ran out of runner memory and are not assessable. The AI-registration and trained-model study is reported [here](docs/open_lung_learned_result.md) ([protocol](docs/open_lung_learned_protocol.md)). The abdomen and liver test is reported [here](docs/abdomen_liver_elastix_result.md) ([protocol](docs/abdomen_liver_elastix_protocol.md)).

## How it works

1. Register each scan pair nine times. Three backbones were tested: a SimpleITK B-spline run with nine combinations of similarity-metric bins and optimizer tolerance; published elastix lung settings with nine small random starting offsets; and the pretrained uniGradICON network with the same nine offsets.
2. Read five signals at each landmark. Disagreement (the spread of the nine results), the round-trip error (inverse consistency), the image residual, the Jacobian deviation and the size of the displacement.
3. Score each signal within each case. Rank landmarks by the signal and compare with the measured landmark error (Spearman correlation and the area under the risk-coverage curve), then report the median over cases with a case-bootstrap interval.
4. Turn a signal into an error bar or radius. Scale it on some patients, then check calibration, likelihood and coverage on others.
5. Check against a known answer. Before the lung studies, the same steps ran on prostate MRI warped by a known synthetic deformation, so the true error was known at every point.

## Quick start

One command, on Python 3.12 to 3.14:

```bash
python -m pip install "truemargin @ git+https://github.com/Kushrishi/truemargin"
truemargin demo     # a synthetic 2-D warp with a known answer, about 2 s
```

The demo registers a warped image with nine registration settings and reports how well the spread of the results ranks the true error, plus a calibrated 90% error radius. It shows how the pieces fit; it is not a study result. From a clone, `truemargin check` re-checks the saved results below, one OK or FAIL line each, and `truemargin trust` checks the [trust report](trust/README.md).

The [user guide](docs/guide/index.md) has a Python tutorial whose output is tested, the full command line and the API reference. `mkdocs serve` shows it as a site.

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
