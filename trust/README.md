# How far to trust TrueMargin

**When several ways of aligning two scans agree, is the alignment right?**

Each result below says what was measured, the number, how uncertain it is, what data it was checked on and what it does not show. Every number is read from the result file that produced it by [`check.py`](check.py), which runs with the tests, so this page cannot drift from the results. Machine-readable version: [`report.json`](report.json). The same format is used in all of Kush Rishi's projects: [kushrishi.com/trust](https://kushrishi.com/trust).

| Question | Answer | Checked on |
| --- | --- | --- |
| [Does disagreement point to where a lung alignment is wrong?](#lung-landmarks) | Criterion met | Level 4, independent data |
| [Does it beat a round-trip check built from the same registrations?](#lung-vs-simple-check) | Inconclusive | Level 3, held-out or reused data |
| [Can one forward and one reverse registration flag their own errors no worse than nine registrations do?](#lung-single-pair) | Criterion met | Level 2, development data |
| [With a pretrained AI registration, does disagreement beat the round-trip check?](#lung-ai-registration) | Criterion met | Level 3, held-out or reused data |
| [Does a trained model of all the signals beat disagreement alone?](#lung-trained-combination) | Inconclusive | Level 3, held-out or reused data |
| [Does disagreement point to where an abdominal alignment is wrong?](#abdomen-landmarks) | Criterion met | Level 4, independent data |
| [On new organs, does a model trained on lung beat disagreement alone?](#abdomen-trained-combination) | Criterion met | Level 4, independent data |
| [At the same coverage, is the error bar tighter than one fixed radius?](#sharper-than-constant) | Criterion met | Level 4, independent data |
| [Does an error radius fitted on lung work on abdomen and liver?](#radius-transfer) | Criterion not met | Level 4, independent data |
| [Is disagreement a usable error bar, scored like the newest published method?](#lung-error-bar) | Criterion met (criterion set afterwards) | Level 3, held-out or reused data |
| [Does disagreement rank error when the true error is known exactly?](#known-answer-ranking) | Criterion met | Level 1, simulated |
| [Can it give a usable error radius in millimetres?](#error-radius) | Criterion not met | Level 1, simulated |
| [Does disagreement rank error as well as the newest training-free error bar (Tian et al. 2026)?](#vs-equivariance) | Criterion not met | Level 3, held-out or reused data |
| [With the same number of members, does the published translation range rank error better than TrueMargin's range?](#vs-equivariance-size-matched) | Criterion not met | Level 3, held-out or reused data |
| [On the same registrations, is disagreement better calibrated than the newest closed-form error bar (Ruggieri et al. 2026)?](#vs-ruggieri) | Criterion not met | Level 3, held-out or reused data |
| [Does disagreement still rank error on independent expert landmarks?](#dirlab-expert-landmarks) | Criterion met | Level 4, independent data |
| [At the same 90% coverage, is the disagreement radius narrower than a constant and than Ruggieri et al.'s error bar?](#radius-width-matched-coverage) | Criterion met | Level 3, held-out or reused data |
| [Does combining disagreement with the round-trip check rank error better than the round-trip check alone?](#copdgene-combined-ranker) | Criterion met | Level 4, independent data |
| [On a second fresh test, does the combined score rank landmark error better than disagreement alone?](#lung250-combined-ranker) | Criterion not met | Level 4, independent data |
| [With the same number of network registrations, does TrueMargin rank landmark error better than the newest training-free method (Tian et al. 2026)?](#bratsreg-equal-cost) | Criterion not met | Level 4, independent data |
| [Does adding TrueMargin's round-trip check to the published translation ensemble (Tian et al. 2026) rank landmark error better on new brain MRI?](#afids-round-trip) | Inconclusive | Level 4, independent data |

**Next check:** Test whether the error signal helps in a real task, such as deciding which contours to recheck in radiotherapy planning, with a clinical partner.

<a id="lung-landmarks"></a>

## Does disagreement point to where a lung alignment is wrong?

**Criterion met.** Yes, moderately, once the registration is good. With published elastix lung settings, disagreement was positively correlated with landmark error in all 29 lung CT pairs. With the first, coarser registration this held in only 23 of 30 cases.

| | |
| --- | --- |
| Number | 0.61: median, across cases, of the Spearman correlation between disagreement and landmark error |
| Uncertainty | 95% interval: 0.56 to 0.70 (case bootstrap, 10,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): Lung-DIR-QA, 29 lung CT cases with 36,941 registration-assisted, expert-checked landmarks. The method was built on other data and the registration uses published settings, not ones tuned here. Plan fixed before the result was seen. |
| Does not show | Ranking is not accuracy: it says where errors are larger, not how large. One registration setting (published elastix lung parameters); 1 of 30 cases ran out of memory. The same cases were analyzed earlier with a coarser registration. Landmark error is not a clinical outcome. |
| Details | [docs/open_lung_elastix_result.md](../docs/open_lung_elastix_result.md) |

<a id="lung-vs-simple-check"></a>

## Does it beat a round-trip check built from the same registrations?

**Inconclusive.** No difference was shown. Mapping each point there and back (inverse consistency, through the mean of the nine forward and nine reverse registrations) did not rank errors differently within the interval; that is not proof they are equally good.

| | |
| --- | --- |
| Number | −0.02: median paired difference in correlation, disagreement minus round-trip check |
| Uncertainty | 95% interval: −0.05 to 0.01 (case bootstrap, 10,000 resamples) |
| Checked on | Level 3 of 5, held-out or reused data (real data kept aside until the method was fixed, or data an earlier test had already examined): the same 29 Lung-DIR-QA cases. Plan fixed before the result was seen. |
| Does not show | The interval rules out a large advantage either way, not a small one. The same held on abdomen and liver (differences −0.01 to +0.01). |
| Details | [docs/open_lung_elastix_result.md](../docs/open_lung_elastix_result.md) |

<a id="lung-single-pair"></a>

## Can one forward and one reverse registration flag their own errors no worse than nine registrations do?

**Criterion met.** Within the pre-set margin, yes. The round trip of a single forward and reverse registration ranked that registration's own landmark error no worse than nine-member disagreement ranked the ensemble's error, within 0.10 in correlation. It was not shown to be better. This compares two checking pipelines: it ranks the error of its own, slightly worse alignment, not a cheaper error bar for the ensemble.

| | |
| --- | --- |
| Number | 0.007: median within-case difference in Spearman correlation, single-pair round trip minus nine-member disagreement (non-inferiority margin 0.10) |
| Uncertainty | 95% interval: −0.015 to 0.032 (case bootstrap, 10,000 resamples) |
| Checked on | Level 2 of 5, development data (real data used while building or tuning the method): the same 29 Lung-DIR-QA cases, already examined in earlier tests; plan and code fixed before any single-pair value existed, and every rerun matched the recorded ensemble member exactly. Plan fixed before the result was seen. |
| Does not show | Ranks the error of its own, slightly worse alignment, not a cheaper error bar for the ensemble. The single registration was less accurate (median case error 3.59 against 3.32 mm) and left more blind spots (423 against 330). Against the ensemble's error, the round trip of the averaged fields ranked better than the pair (-0.038, -0.073 to -0.033). Development data, elastix only; nothing is claimed for uniGradICON. |
| Details | [docs/round_trip_pair_result.md](../docs/round_trip_pair_result.md) |

<a id="lung-ai-registration"></a>

## With a pretrained AI registration, does disagreement beat the round-trip check?

**Criterion met.** Yes, with this network. Using the uniGradICON foundation model, disagreement ranked landmark error better than mapping each point there and back, and was positive in all 30 cases.

| | |
| --- | --- |
| Number | 0.15: median paired difference in correlation, disagreement minus round-trip check |
| Uncertainty | 95% interval: 0.08 to 0.18 (case bootstrap, 10,000 resamples) |
| Checked on | Level 3 of 5, held-out or reused data (real data kept aside until the method was fixed, or data an earlier test had already examined): Lung-DIR-QA, 30 lung CT cases with 37,855 registration-assisted, expert-checked landmarks; the network was used as published, without retraining or tuning. Plan fixed before the result was seen. |
| Does not show | The network is trained to be inverse consistent, which may make its round-trip check less informative; with elastix the two signals were level. Run without the network's optional per-case fine-tuning, which did not fit the available memory. Ranking is not accuracy. |
| Details | [docs/open_lung_learned_result.md](../docs/open_lung_learned_result.md) |

<a id="lung-trained-combination"></a>

## Does a trained model of all the signals beat disagreement alone?

**Inconclusive.** Not established. A random forest trained on half the cases ranked error slightly better than disagreement alone on the other half, but the interval includes no gain. It did estimate the error in millimetres better than a fixed guess.

| | |
| --- | --- |
| Number | 0.04: median paired difference in correlation on held-out cases, forest minus disagreement (uniGradICON registration) |
| Uncertainty | 95% interval: −0.01 to 0.12 (case bootstrap, 10,000 resamples) |
| Checked on | Level 3 of 5, held-out or reused data (real data kept aside until the method was fixed, or data an earlier test had already examined): 15 even-numbered Lung-DIR-QA cases held out from training; the forest was trained on the 15 odd-numbered cases. Plan fixed before the result was seen. |
| Does not show | With elastix registration the forest did beat both disagreement and the round-trip check, by about 0.05, but that analysis was not blind. Five hand-made features; not the published models of Sokooti et al. Trained and tested on one dataset. On abdomen and liver, in a test fixed in advance, a newer trained model did beat disagreement alone: see abdomen-trained-combination. |
| Details | [docs/open_lung_learned_result.md](../docs/open_lung_learned_result.md) |

<a id="abdomen-landmarks"></a>

## Does disagreement point to where an abdominal alignment is wrong?

**Criterion met.** Yes, on a new body region, in a fresh test fixed in advance. On abdominal CT, places where the nine registrations disagreed more had larger landmark errors in 25 of 27 cases; on liver CT the link was weaker but held under all three readings of the landmark files.

| | |
| --- | --- |
| Number | 0.67: median, across abdominal cases, of the Spearman correlation between disagreement and landmark error |
| Uncertainty | 95% interval: 0.61 to 0.76 (case bootstrap, 10,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): Abdominal-DIR-QA, 27 of 30 abdominal CT cases (1,684 registration-assisted landmarks; 3 cases stopped when the cloud machine shut down) and Liver-DIR-QA, 37 of 40 cases; the same elastix lung settings, not tuned for abdomen. Plan fixed before the result was seen. |
| Does not show | The lung settings registered abdomen poorly (median case error about 12 mm), so this shows ranking on hard cases, not on clinical-quality alignments. Liver median correlation 0.46 (0.31 to 0.56). The round-trip check, built from the same nine registrations in each direction, showed no established difference in ranking on either organ. Ranking is not accuracy. |
| Details | [docs/abdomen_liver_elastix_result.md](../docs/abdomen_liver_elastix_result.md) |

<a id="abdomen-trained-combination"></a>

## On new organs, does a model trained on lung beat disagreement alone?

**Criterion met.** Yes. A random forest trained only on lung cases ranked abdominal and liver landmark errors better than disagreement alone, in a test fixed before these organs were opened.

| | |
| --- | --- |
| Number | 0.05: median paired difference in per-case correlation, trained model minus disagreement, abdomen |
| Uncertainty | 95% interval: 0.02 to 0.09 (case bootstrap, 10,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): Abdominal-DIR-QA, 27 of 30 abdominal CT cases (1,684 registration-assisted landmarks; 3 cases stopped when the cloud machine shut down) and Liver-DIR-QA, 37 of 40 cases; the same elastix lung settings, not tuned for abdomen; the model saw lung cases only. Plan fixed before the result was seen. |
| Does not show | Liver: +0.12 (0.03 to 0.19). Its millimetre estimates were less accurate than the earlier version's on both organs. Not better than the earlier version (v1) at ranking. |
| Details | [docs/abdomen_liver_elastix_result.md](../docs/abdomen_liver_elastix_result.md) |

<a id="sharper-than-constant"></a>

## At the same coverage, is the error bar tighter than one fixed radius?

**Criterion met.** On abdomen, yes: calibrated to cover about 90% of landmarks, the disagreement-based radius was on average three quarters the size of a fixed radius. On liver there was no gain.

| | |
| --- | --- |
| Number | 0.75: median per-case ratio of mean radius, disagreement-based (by quintile) over fixed, abdomen, both at matched coverage |
| Uncertainty | None given: The result file stores the interval as a log ratio (−0.50 to −0.18), which is 0.60 to 0.84 as a ratio; 22 of 27 cases were narrower |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): Abdominal-DIR-QA, 27 of 30 abdominal CT cases (1,684 registration-assisted landmarks; 3 cases stopped when the cloud machine shut down) and Liver-DIR-QA, 37 of 40 cases; the same elastix lung settings, not tuned for abdomen; radii calibrated leaving each case out. Plan fixed before the result was seen. |
| Does not show | Liver: 0.98, interval includes no gain. Both bars are calibrated on the same organ, leaving each case out; this is not transfer from lung. Coverage in the worst fifth of landmarks was no better than a fixed radius. Narrower on average, not in the widest cases: the 90th-percentile radius was 1.18 times the fixed radius (interval 0.80 to 1.41), no established difference. |
| Details | [docs/learned_vs_constant_protocol.md](../docs/learned_vs_constant_protocol.md) |

<a id="radius-transfer"></a>

## Does an error radius fitted on lung work on abdomen and liver?

**Criterion not met.** Not on abdomen: a 90% radius fitted on lung covered 79% of abdominal landmark errors per case. On liver it held (90%).

| | |
| --- | --- |
| Number | 0.79: mean per-case coverage of the lung-fitted 90% radius, abdomen |
| Uncertainty | 95% interval: 0.70 to 0.86 (case bootstrap, 2,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): Abdominal-DIR-QA, 27 of 30 abdominal CT cases (1,684 registration-assisted landmarks; 3 cases stopped when the cloud machine shut down) and Liver-DIR-QA, 37 of 40 cases; the same elastix lung settings, not tuned for abdomen. Plan fixed before the result was seen. |
| Does not show | Liver 0.90 (0.82 to 0.96), holding under all three readings. The worst abdominal case was covered 18% of the time. Radii are wide (median about 18 mm) because the lung settings register abdomen poorly. |
| Details | [docs/abdomen_liver_elastix_result.md](../docs/abdomen_liver_elastix_result.md) |

<a id="lung-error-bar"></a>

## Is disagreement a usable error bar, scored like the newest published method?

**Criterion met (criterion set afterwards).** Yes, on lung CT. Scaled once on other patients, it beat a constant error bar on held-out likelihood in 19 of 21 Lung-DIR-QA cases, and its calibration error was 0.97 mm against 1.26 mm for the constant.

| | |
| --- | --- |
| Number | 0.97 mm: landmark calibration error on held-out patients (Smolders et al. 2023), elastix, cases with RMS error up to 10 mm |
| Uncertainty | None given: The analysis reports one held-out calibration error per engine and dataset; no interval was computed for it. |
| Checked on | Level 3 of 5, held-out or reused data (real data kept aside until the method was fixed, or data an earlier test had already examined): Lung-DIR-QA, 21 cases and 26,369 landmarks, 5-fold split by patient. Scored with the metrics of Ruggieri et al. 2026. Plan not fixed in advance. |
| Does not show | Exploratory: chosen after the lung results were known. Run on the same cases against their error bar in vs-ruggieri. Lung CT only. |
| Details | [docs/open_lung_calibration_result.md](../docs/open_lung_calibration_result.md) |

<a id="known-answer-ranking"></a>

## Does disagreement rank error when the true error is known exactly?

**Criterion met.** Yes. On prostate MRI warped by a known amount, disagreement ranked error in all 10 held-out anatomies.

| | |
| --- | --- |
| Number | 0.68: median, across anatomies, of the Spearman correlation between disagreement and true error |
| Uncertainty | 95% interval: 0.30 to 0.83 (anatomy bootstrap) |
| Checked on | Level 1 of 5, simulated (the right answer was made by a program): 30 synthetic deformations of 10 held-out prostate MRI anatomies. Plan fixed before the result was seen. |
| Does not show | Synthetic warps are smoother and simpler than real anatomy changes. |
| Details | [docs/hyperparameter_known_gt_result.md](../docs/hyperparameter_known_gt_result.md) |

<a id="error-radius"></a>

## Can it give a usable error radius in millimetres?

**Criterion not met.** Only a loose one. Radii set for 90% coverage on separate anatomies covered 97.7% of errors, so they are wider than needed, and one anatomy got a 70.7 mm radius.

| | |
| --- | --- |
| Number | 3.9 mm: median radius at a 90% coverage target, Prostate-3T held-out anatomies |
| Uncertainty | Middle half of anatomies: 3.2 to 4.8 mm (interquartile range of per-anatomy median radii) |
| Checked on | Level 1 of 5, simulated (the right answer was made by a program): known synthetic warps; 30 calibration and 30 held-out prostate MRI anatomies. Plan fixed before the result was seen. |
| Does not show | Coverage was checked only on synthetic warps. Not tested on real landmarks. Superseded by tests on real landmarks: see radius-transfer and sharper-than-constant. |
| Details | [docs/m6_phase_b_evaluation_result.md](../docs/m6_phase_b_evaluation_result.md) |

<a id="vs-equivariance"></a>

## Does disagreement rank error as well as the newest training-free error bar (Tian et al. 2026)?

**Criterion not met.** No. On the same network, the published translation version ranked landmark error a little better than TrueMargin's nine-member ensemble, in 27 of 30 cases. The version the paper recommends (B-spline) ranked no better and made the registration less accurate.

| | |
| --- | --- |
| Number | 0.035: median paired difference in correlation, published translation ensemble minus TrueMargin offset ensemble |
| Uncertainty | 95% interval: 0.027 to 0.044 (case bootstrap, 10,000 resamples) |
| Checked on | Level 3 of 5, held-out or reused data (real data kept aside until the method was fixed, or data an earlier test had already examined): Lung-DIR-QA, 30 lung CT cases with registration-assisted, expert-checked landmarks; uniGradICON used as published; both methods with settings fixed before the run. Plan fixed before the result was seen. |
| Does not show | On lung the published arm used 50 members and a wider shift range than TrueMargin's 9 members. A later size-matched test on abdomen and liver (claim vs-equivariance-size-matched) found no established difference at 50 members each. One network only. Ranking is not accuracy. |
| Details | [docs/open_lung_equivariance_result.md](../docs/open_lung_equivariance_result.md) |

<a id="vs-equivariance-size-matched"></a>

## With the same number of members, does the published translation range rank error better than TrueMargin's range?

**Criterion not met.** Not shown. With 50 members each on uniGradICON, the published translation range and TrueMargin's range showed no difference in ranking landmark error on 70 abdomen and liver cases (TrueMargin better in 40 of 70). As shipped (50 against TrueMargin's 9 members), the published method still ranked better, so TrueMargin is second.

| | |
| --- | --- |
| Number | 0.014: median paired difference in correlation, published translation ensemble minus TrueMargin offset ensemble, both 50 members |
| Uncertainty | 95% interval: −0.007 to 0.027 (case bootstrap, 10,000 resamples) |
| Checked on | Level 3 of 5, held-out or reused data (real data kept aside until the method was fixed, or data an earlier test had already examined): Abdominal-DIR-QA (30) and Liver-DIR-QA (40) cases with registration-assisted, expert-checked landmarks; uniGradICON used as published; plan fixed before any of these cases was registered. Plan fixed before the result was seen. |
| Does not show | No established difference is not equivalence; the interval allows a gap up to 0.027. Going from 9 to 50 TrueMargin members was not established to help pooled (+0.010, -0.002 to 0.019), only on liver alone. One network only. Ranking is not accuracy. |
| Details | [docs/size_matched_equivariance_result.md](../docs/size_matched_equivariance_result.md) |

<a id="vs-ruggieri"></a>

## On the same registrations, is disagreement better calibrated than the newest closed-form error bar (Ruggieri et al. 2026)?

**Criterion not met.** No. Scored with their calibration measure on lung CT, the two were not separable, and on abdomen and liver their error bar had the lower calibration error. A constant error bar beat both on lung. Disagreement ranked the worse landmarks within each case better, a use their paper does not claim (correlation 0.62 against 0.21 on lung; descriptive, no test was set for ranking).

| | |
| --- | --- |
| Number | 0.31 mm: difference in landmark calibration error (Smolders et al. 2023), disagreement minus Ruggieri sigma_h, landmarks with error up to 10 mm |
| Uncertainty | 95% interval: −0.05 to 0.34 mm (case bootstrap, 2,000 resamples) |
| Checked on | Level 3 of 5, held-out or reused data (real data kept aside until the method was fixed, or data an earlier test had already examined): Lung-DIR-QA, 29 lung CT cases and 30,839 registration-assisted, expert-checked landmarks, elastix fields; their method reimplemented from their public code. Plan fixed before the result was seen. |
| Does not show | Their error bar was reimplemented from their code, not run as released. Our registrations, not theirs. The calibration error used here rewards error bars that hardly vary. |
| Details | [docs/ruggieri_head_to_head_result.md](../docs/ruggieri_head_to_head_result.md) |

<a id="dirlab-expert-landmarks"></a>

## Does disagreement still rank error on independent expert landmarks?

**Criterion met.** Yes. On DIR-Lab lung 4DCT, with landmarks placed by experts at another centre, disagreement ranked landmark error in all 9 primary cases. It did not beat the round-trip check, and the radius fitted on other lungs was wider than needed (95.6% coverage at a 90% target).

| | |
| --- | --- |
| Number | 0.57: median within-case Spearman correlation between disagreement and landmark error |
| Uncertainty | 95% interval: 0.41 to 0.61 (case bootstrap, 10,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): DIR-Lab 4DCT, 9 cases (case 7 excluded in advance) and 2,700 expert landmarks; plan and code fixed before any landmark was read. Plan fixed before the result was seen. |
| Does not show | No better than the round-trip check (difference 0.003, -0.004 to 0.19). 31 blind spots in 8 of 9 cases. Learned parts showed no gain here. Ten cases from one centre. |
| Details | [docs/dirlab_elastix_result.md](../docs/dirlab_elastix_result.md) |

<a id="radius-width-matched-coverage"></a>

## At the same 90% coverage, is the disagreement radius narrower than a constant and than Ruggieri et al.'s error bar?

**Criterion met.** Yes, on re-used lung cases. Scaled so 90% of landmark errors fall inside, the disagreement radius was 0.64 of a constant's width and 0.70 of Ruggieri et al.'s on 29 Lung-DIR-QA cases (median 9.7 mm against 15.3 and 14.3 mm). On 5 POPI cases the order differed.

| | |
| --- | --- |
| Number | 0.64: median over cases of the width ratio at matched 90% coverage, disagreement over constant |
| Uncertainty | 95% interval: 0.48 to 0.78 (case bootstrap, 10,000 resamples, scale refitted in each) |
| Checked on | Level 3 of 5, held-out or reused data (real data kept aside until the method was fixed, or data an earlier test had already examined): Lung-DIR-QA, 29 cases and 36,941 landmarks examined in earlier tests; stored errors and error bars only; plan fixed before computing. Plan fixed before the result was seen. |
| Does not show | Scale fitted on the same cases; a cross-fitted check gave the same order but over-covered (93 to 94%). Radii are wide (about 10 to 15 mm) because errors have long tails with this registration. On 5 well-registered POPI cases the order differed (disagreement 3.7 mm against constant 3.4). Abdomen and liver not tested yet: held back until the abdomen registration study reports. |
| Details | [docs/radius_width_result.md](../docs/radius_width_result.md) |

<a id="copdgene-combined-ranker"></a>

## Does combining disagreement with the round-trip check rank error better than the round-trip check alone?

**Criterion met.** Yes, on a fresh test. A combined score fixed on Lung-DIR-QA beforehand ranked landmark error better than the round-trip check alone in 8 of 10 DIR-Lab COPDgene cases. It was not better than disagreement alone, and the registration on these cases was poor (11.5 mm mean error).

| | |
| --- | --- |
| Number | 0.088: median within-case difference in Spearman correlation, combined score minus round-trip check |
| Uncertainty | 95% interval: 0.019 to 0.114 (case bootstrap, 10,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): DIR-Lab COPDgene, 10 cases and 3,000 expert landmarks (Castillo et al. 2013); weight, plan and code fixed before any landmark was read. Plan fixed before the result was seen. |
| Does not show | No better than disagreement alone (difference -0.002, -0.12 to 0.11). Sign test p = 0.11 (8 of 10 cases); the pre-set test was the bootstrap interval. Poor registration: mean error 11.5 mm, from 23.4 mm before registration. Ten cases from one centre. Did not repeat on a second fresh set: on 15 Lung250M-4B pairs the gain over the round-trip check was +0.031 (-0.008 to 0.051), not shown. |
| Details | [docs/combined_ranker_result.md](../docs/combined_ranker_result.md) |

<a id="lung250-combined-ranker"></a>

## On a second fresh test, does the combined score rank landmark error better than disagreement alone?

**Criterion not met.** No. On 15 Lung250M-4B breath-hold pairs the combined score was not shown to rank landmark error better than disagreement alone (-0.008, -0.020 to 0.033; better in 6 of 15). It was not shown to beat the round-trip check either (+0.031, -0.008 to 0.051), so the COPDgene gain did not repeat. The registration was good (mean error 2.9 mm). Adding the round trip, which doubles the registrations, was not shown to add to disagreement alone.

| | |
| --- | --- |
| Number | −0.008: median within-case difference in Spearman correlation, combined score minus disagreement |
| Uncertainty | 95% interval: −0.020 to 0.033 (case bootstrap, 10,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): Lung250M-4B, 15 validation pairs with manual landmarks (Falta et al. 2023); setting, weight, runner and code fixed before any test pair was registered. Plan fixed before the result was seen. |
| Does not show | Loader fixes (check scope, header spacing) were made after the landmark file was opened for the loader check and before any registration; see the protocol amendments. Two scan groups (5 inhale-exhale, 10 follow-up); per-group results are descriptive. No published uncertainty method has been run on Lung250M-4B, so there is no same-data comparator; Learn2Reg and the dataset paper rank registration accuracy only. |
| Details | [docs/lung250_result.md](../docs/lung250_result.md) |

<a id="bratsreg-equal-cost"></a>

## With the same number of network registrations, does TrueMargin rank landmark error better than the newest training-free method (Tian et al. 2026)?

**Criterion not met.** Not shown. On 140 BraTS-Reg brain MRI pairs with expert landmarks, both methods got nine uniGradICON registrations per case. TrueMargin's score ranked landmark error better in 80 of 140 cases, but the interval reaches zero, so no difference is shown. With a median of 8 landmarks per pair the test had little power. The registration was useful (median case error 2.62 mm against 3.90 mm before registration).

| | |
| --- | --- |
| Number | 0.057: median within-case difference in Spearman correlation, TrueMargin combined score minus the published translation ensemble, nine registrations each |
| Uncertainty | 95% interval: 0.000 to 0.143 (case bootstrap, 10,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): BraTS-Reg training set, 140 pre-operative and follow-up brain MRI pairs with 6 to 20 expert landmarks each (Baheti et al.); never used before by TrueMargin or uniGradICON; plan, runner and power check fixed before the archive was downloaded. Plan fixed before the result was seen. |
| Does not show | Low power: 8 landmarks per pair (median); the power check fixed in advance gave about a 28% chance of detecting a gain of 0.045. No established difference is not equivalence; the interval allows a gap from 0 to 0.143. Secondary, no multiplicity correction: adding the round-trip check to the published translation ensemble ranked better than the published method (+0.077, 0.019 to 0.153); this is a lead to test on new data, not a claim. One network (uniGradICON without instance optimisation), one MRI sequence (contrast-enhanced T1). Ranking is not accuracy. |
| Details | [docs/bratsreg_equal_cost_result.md](../docs/bratsreg_equal_cost_result.md) |

<a id="afids-round-trip"></a>

## Does adding TrueMargin's round-trip check to the published translation ensemble (Tian et al. 2026) rank landmark error better on new brain MRI?

**Inconclusive.** Not settled. On 72 AFIDs brain MRI subjects with 32 expert fiducials each, the fixed check of whether the network registered usefully failed: uniGradICON made errors worse on 36 of the 40 contrast-enhanced 1.5 T scans, so every verdict is descriptive. The pooled difference was +0.010, with an interval from -0.052 to 0.092. The round trip is not added as an option.

| | |
| --- | --- |
| Number | 0.010: median within-subject difference in Spearman correlation, translation ensemble with the round trip minus the translation ensemble alone, nine registrations |
| Uncertainty | 95% interval: −0.052 to 0.092 (case bootstrap, 10,000 resamples) |
| Checked on | Level 4 of 5, independent data (real data from a different source that no earlier test had examined, kept aside until the method was fixed): AFIDs LHSCPD (40, 1.5 T, gadolinium-enhanced) and SNSX (32, 7 T) T1w scans with expert fiducials, registered to MNI152NLin2009cAsym; never used before by TrueMargin; plan, runner and power check fixed before download. Plan fixed before the result was seen. |
| Does not show | Registration check failed: median subject error 18.0 mm after the network against 5.1 mm after the affine alone, all on LHSCPD (25.8 against 7.0 mm); SNSX registered (3.3 against 4.3 mm). Cause of the LHSCPD failure not tested; likely the gadolinium contrast. SNSX alone (+0.070, 0.001 to 0.171) is a cohort read after the gate and is not evidence. One network (uniGradICON without instance optimisation). Ranking is not accuracy. |
| Details | [docs/afids_round_trip_result.md](../docs/afids_round_trip_result.md) |

## Evidence levels

Every project uses these five levels. Higher levels are harder to reach.

1. **Simulated:** the right answer was made by a program.
2. **Development data:** real data used while building or tuning the method.
3. **Held-out or reused data:** real data kept aside until the method was fixed, or data an earlier test had already examined.
4. **Independent data:** real data from a different source that no earlier test had examined, kept aside until the method was fixed.
5. **Outside use:** someone else ran it on their own data.
