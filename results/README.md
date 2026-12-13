# Results

This directory holds the saved numerical results and the records that identify how each was produced (protocol, software revision and configuration). Raw images and intermediate registration files are stored outside Git.

Folder and file names keep short study codes so that existing links and checking commands still work:

| Code in file names | Study |
| --- | --- |
| `m4`, `hyperparameter_known_gt` | Ranking study: 10 anatomies, 3 known deformations each, 1,500 locations |
| `m5` | Failure analysis of the ranking study's saved outputs |
| `m6_phase_a` | Calibration: fitting error-bound radii on 30 anatomies |
| `m6_phase_b` | Evaluation: applying those fixed radii to 30 separate anatomies |
| `m6_exploratory` | Analyses chosen after the calibration and evaluation results were known |

## Ranking study set-up check

`hyperparameter_known_gt_geometry_preflight.*` records a geometry-only check, run before any uncertainty result, that all **30 / 30** synthetic deformation cases were valid (second amended version of the check).

- `hyperparameter_known_gt_geometry_preflight.md`: short reviewed summary and its limits;
- `hyperparameter_known_gt_geometry_preflight.json`: the full 30-case geometry record;
- `known_gt_data_acquisition.json`: which image series and tumour-extent masks were used, and where they came from.

These files contain no uncertainty-versus-error result.

## Failure analysis (`m5/`)

A descriptive look at where the completed ranking study's spread signal fails, using only its saved outputs.

- `m5_sigma_blind_spots.csv`: the 39 locations with low spread but high error, rebuilt from the ten saved per-anatomy result files;
- `m5_case_characterization.csv`: all 30 deformation cases;
- `m5_case_failure_table.csv`: cases with a low-spread/high-error location, a negative rank correlation, no extra error in the high-spread quarter, or an invalid comparator;
- `m5_anatomy_comparator_table.csv`: per-anatomy summaries for spread and the comparators.

The analysis command rebuilds all 1,500 location values in memory from the saved ranking-study files (kept outside this repository) and writes figures to a chosen folder; those larger outputs are not versioned. It does not rerun registration, change the estimator or the region studied, or add a new hypothesis test.

## Calibration and evaluation

- `m6_phase_a/`: calibration bundle, input and geometry identities, protocol copies, per-anatomy result files and the fitted thresholds.
- `m6_phase_b/`: evaluation bundle using the fixed thresholds, per-location numerical records, identities, protocol copies and coverage/radius summaries.
- `m6_exploratory/`: analyses chosen after outcomes were known. They are descriptive and are not additional confirmatory studies. `ranking_metrics.json` holds the post-hoc risk-coverage and sparsification metrics described in the main README.

Use the [verification commands](../docs/reproduction.md) before relying on the bundles. The [research guide](../research/README.md) has more on each study.
