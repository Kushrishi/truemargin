# Lung error bars on the terms of the 2026 closed-form predictor

> **Correction, 2026-12-15.** The comparator paper (Phys. Med. Biol. 71(22):225018,
> 2026, doi:10.1088/1361-6560/aec10c) is first-authored by Riccardo Ruggieri. Read
> "Naccarato et al." below as **Ruggieri et al.** Two further corrections: the
> paper's abstract gives its Spearman range (−0.11 to +0.34) without saying whether
> it is within each case or pooled over landmarks, so the comparison with our
> within-case medians below is indicative only, not like for like; and the 10 mm
> exclusion rule is taken from that abstract alone. The numbers in this document
> are unchanged.

**Result.** Scored the way Naccarato et al. (2026) score their closed-form error bar, disagreement between registrations gives a better-calibrated error bar than a constant one in most lung cases, and ranks landmark error about twice as well as the best figure that paper reports.

This is an exploratory analysis of results already in the repository. Nothing was re-registered, and the analysis plan was not fixed before the numbers were seen.

## Why this comparison

[Naccarato et al., Phys. Med. Biol. 2026](https://doi.org/10.1088/1361-6560/aec10c) is the newest and broadest published test of registration error bars on real landmarks: 44,778 landmarks on four open CT datasets, including Lung-DIR-QA, and four engines, including elastix and uniGradICON. Their error bar is a closed-form formula with one scale factor fitted to landmarks. They report that:

- its landmark calibration error stays within the 0.41 to 1.34 mm range of earlier work (Smolders et al. 2023), but a constant error bar fitted the same way does too;
- it beats a constant error bar on held-out likelihood in 13 of 16 dataset and engine pairs;
- it ranks landmarks by error weakly, with Spearman correlations from −0.11 to +0.34.

Those figures are read from the published abstract. Their code was not run here.

## Method

For each engine and dataset, each signal s becomes an error bar sigma = f × s, with f fitted by grid search to minimise landmark calibration error (LECE) on the training folds of a 5-fold split by patient, then scored on the held-out patients. Following Naccarato et al., cases whose final RMS landmark error is above 10 mm are left out; results with every case are in the summary file.

- **Signals:** disagreement (spread of the nine-member ensemble), round-trip error (inverse consistency), and a constant.
- **LECE:** Smolders et al. 2023, eq. 9: bin landmarks by predicted sigma in 0.25 mm bins and average |RMSE − mean sigma| weighted by bin size.
- **Likelihood:** mean held-out log-density of the 3-D error distance, treating the error as isotropic Gaussian (a Maxwell distribution for the distance).
- **Ranking:** Spearman correlation between signal and landmark error, within each case (median over cases) and pooled over all landmarks.

The source papers do not say whether sigma describes the 3-D distance or each axis. Here sigma is the predicted RMS of the 3-D distance. Code: [`scripts/open_lung_calibration_compare.py`](../scripts/open_lung_calibration_compare.py). Numbers: [`results/open_lung_calibration/summary.json`](../results/open_lung_calibration/summary.json).

## Results

Cases with RMS error up to 10 mm. LECE in mm, lower is better. Log-likelihood per landmark, higher is better.

| Engine | Data | Cases | Signal | Held-out LECE | Log-likelihood | Beats constant (cases) | Ranking, median case | Ranking, pooled |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |
| elastix | Lung-DIR-QA | 21 | Disagreement | 0.97 | −2.84 | 19 of 21 | 0.60 | 0.75 |
| elastix | Lung-DIR-QA | 21 | Round trip | 2.58 | −21.86 | 5 of 21 | 0.58 | 0.69 |
| elastix | Lung-DIR-QA | 21 | Constant | 1.26 | −4.87 | | | |
| uniGradICON | Lung-DIR-QA | 27 | Disagreement | 0.86 | −2.32 | 23 of 27 | 0.65 | 0.75 |
| uniGradICON | Lung-DIR-QA | 27 | Round trip | 0.60 | −3.46 | 20 of 27 | 0.53 | 0.62 |
| uniGradICON | Lung-DIR-QA | 27 | Constant | 1.31 | −3.97 | | | |
| elastix | POPI | 5 | Disagreement | 0.72 | −2.29 | 5 of 5 | 0.50 | 0.44 |
| elastix | POPI | 5 | Constant | 1.04 | −3.23 | | | |
| uniGradICON | POPI | 6 | Disagreement | 1.13 | −2.80 | 5 of 6 | 0.47 | 0.52 |
| uniGradICON | POPI | 6 | Constant | 1.65 | −3.42 | | | |

What it shows:

- **Calibration alone does not separate methods, as Naccarato et al. found.** The constant error bar's LECE (1.26 and 1.31 mm on Lung-DIR-QA) is inside the 0.41 to 1.34 mm reference range too.
- **Likelihood and ranking do.** The disagreement error bar beat a constant one on held-out likelihood in 19 of 21 and 23 of 27 Lung-DIR-QA cases (sign test p = 0.0002 and 0.0003), and in 10 of 11 POPI cases.
- **Ranking is where the gap is.** Disagreement's within-case median Spearman is 0.60 to 0.65 on Lung-DIR-QA, against −0.11 to +0.34 reported for the closed-form predictor on its four datasets.
- **The data are not the reason.** Two ingredients of a closed-form predictor, Jacobian deviation and image residual, rank error with within-case medians of 0.21 to 0.36 on the same Lung-DIR-QA cases, inside the published range.
- **The round-trip check is mixed.** With uniGradICON it gives the lowest LECE (0.60 mm) and beats a constant in 20 of 27 cases; with elastix it is badly calibrated (2.58 mm).

## Limits

- Not a head-to-head on identical code. The comparator's numbers come from its abstract and pool four datasets; only Lung-DIR-QA is shared, and their per-dataset values were not available.
- Exploratory: the analysis was written after the lung results were known. A first version assigned five of six POPI cases to one fold because their names carry no number; it was corrected to a fixed round-robin before these results were written.
- Jacobian deviation and residual can be zero where the error is not, so their calibration under a pure scale is not a fair test. Only their ranking is reported.
- Disagreement costs nine registrations per case; the closed-form predictor needs one.
- Lung CT only. The comparator also covers abdomen and liver, which are the next datasets to add.
