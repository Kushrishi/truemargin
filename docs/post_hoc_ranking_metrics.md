# Post-hoc ranking metrics (not a new experiment)

Uncertainty work usually reports ranking curves as well as correlations, so [`scripts/ranking_metrics.py`](../scripts/ranking_metrics.py) adds risk-coverage (AURC) and sparsification summaries. It is a **post-hoc analysis of outputs already saved in the repository**, chosen after all results were known. No registration was rerun and no saved record changed.

The per-location values from the ranking study ([result](hyperparameter_known_gt_result.md)) are not saved in the repository, so that study cannot be re-scored this way. The analysis instead uses the 60 saved anatomy records from the calibration study (a different prostate MRI dataset, one deformation per anatomy, 50 locations each). It compares spread and ICE on the 58 anatomies where ICE is available, with every anatomy weighted equally.

| Per-anatomy summary, 58 anatomies | Spread | ICE | Oracle |
| --- | ---: | ---: | ---: |
| Median within-anatomy Spearman | 0.167 | 0.157 | 1 |
| Median normalized AURC (0 = oracle, 1 = random) | 0.795 | 0.807 | 0 |
| Anatomies ranked worse than random | 21 | 19 | 0 |
| Mean error kept after removing the 25% most uncertain locations | 95.1% | 94.2% | 78.6% |
| Mean error kept after removing 50% | 92.0% | 91.7% | 61.9% |

ICE had the lower excess AURC in 30 anatomies and spread in 28. In these records, both signals rank errors only slightly better than chance within an anatomy, much more weakly than in the ranking study. The two studies use different data and designs, and this analysis does not explain the gap. Definitions are in the script docstring; the full output is [`results/m6_exploratory/ranking_metrics.json`](../results/m6_exploratory/ranking_metrics.json). Numbers above are rounded from that file.

To check it: `python scripts/ranking_metrics.py . --check` recomputes the metrics and fails if they differ from the saved file.
