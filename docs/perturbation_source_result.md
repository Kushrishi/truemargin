# Perturbation source study: result

Run on 2026-12-24 under `docs/perturbation_source_protocol.md` (frozen in PR 220,
runner fix PR 222), runs 51523458396 and 51582092360 (see
`docs/perturbation_source_run_notes.md`). The comparison ran once, as merged, and is
`results/perturbation_source/compare.json`. Evidence level: development (these
Lung-DIR-QA landmarks were used before), elastix only, forward direction.

## Outcome

`offset_about_as_well_seed_not_established`. In the protocol's words, on Lung-DIR-QA
development cases, elastix only: varying the start offset alone ranked error about as
well as the full ensemble; for the random seed alone this was not established. No
sentence says which source carries the ranking.

## Numbers

29 of 29 cases analysed, 87 of 87 records, none lost.

Primary, D = median over cases of rho(arm) minus rho(planned), against the planned
mean field's error, 97.5% case bootstrap (10,000 resamples, seed 20261224), margin 0.10:

| Arm | Median D | 97.5% interval | 95% interval | Cases above planned | Verdict |
|---|---|---|---|---|---|
| offset only | -0.031 | -0.048 to -0.008 | -0.038 to -0.014 | 7 of 29 | ranks about as well |
| seed only | -0.072 | -0.130 to -0.056 | -0.111 to -0.056 | 0 of 29 | not established |

Sensitivity (each arm against its own mean field's error) gives the same verdicts:
offset only -0.015 (-0.032 to 0.005), seed only -0.070 (-0.132 to -0.050). Primary
and sensitivity agree.

Reported with no verdict: median within-case rho, planned 0.61, offset only 0.57,
seed only 0.50. Median landmark spread: planned 0.45 mm, offset only 0.30 mm, seed
only 0.38 mm. Neither arm is flagged as giving almost no disagreement. Within-case
Spearman of each single-source spread with the planned spread: offset 0.80, seed
0.88. D_seed minus D_offset: -0.037 (95% interval -0.107 to -0.026).

The 97.5% interval for seed only is entirely below zero. Its lower end (-0.130) passes
the -0.10 margin, so the protocol's verdict is "not established", not "ranks worse".
Every case ranked a little worse with the seed alone than with both sources. The
paper uses the protocol's sentence only.

## Reproduction of the saved ensemble

The rerun planned arm matched the saved Lung-DIR-QA ensemble exactly in all 29 cases
(largest member mean displacement gap 0.0 mm, landmark spread gap 0.0 mm; tolerance
0.05 mm). The earlier lung results stand.
