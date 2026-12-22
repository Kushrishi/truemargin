# Size-matched test result: offset ensemble against the equivariance translation family

Plan: [size_matched_equivariance_protocol.md](size_matched_equivariance_protocol.md),
frozen in PR #177 before any abdomen or liver case was registered with
uniGradICON. Run 49809075999 (source commit 61f7572), compared with
`scripts/size_matched_compare.py`. Numbers: `results/size_matched_equivariance/compare.json`.
No deviations from the plan.

## Data

70 cases with all three ensembles complete: 30 Abdominal-DIR-QA and 40
Liver-DIR-QA, uniGradICON used as published. Landmarks are registration-assisted,
expert-checked landmarks. Liver is read three ways as fixed in the plan
(primary reading and two index-base sensitivity readings).

Arms, all on the same network and cases:

* `translation50`: Tian, Hu and Iglesias (2026) translation family, 50 members,
  their range.
* `offset50`: TrueMargin offset family, 50 members, TrueMargin's 2 mm range.
* `offset9`: the first 9 members of `offset50`, which is what TrueMargin ships.

Score: per-case Spearman rho of ensemble spread against landmark error; median
paired difference with a case bootstrap 95% interval (10,000 replicates).

## Result

| Comparison | Median difference in rho (95% CI) | First arm better | Verdict |
|---|---|---|---|
| **Primary:** `translation50` minus `offset50`, pooled | +0.014 (-0.007 to 0.027) | 40 of 70 | No established difference |
| same, liver one-based reading | +0.005 (-0.002 to 0.021) | 40 of 70 | No established difference |
| same, liver z one-based reading | +0.011 (-0.003 to 0.019) | 41 of 70 | No established difference |
| `offset50` minus `offset9`, pooled | +0.010 (-0.002 to 0.019) | 42 of 70 | No established difference |
| `translation50` minus `offset9`, pooled | +0.028 (0.003 to 0.042) | 45 of 70 | Translation ranks better |

Median per-case rho: `translation50` 0.556, `offset50` 0.539, `offset9` 0.501.

Each cohort alone gave no established difference for the primary comparison
(abdomen +0.018, -0.005 to 0.037; liver +0.008, -0.014 to 0.032). Mean error
did not differ between `translation50` and `offset50` on either organ.
`offset50` ranked better than `offset9` on liver alone (+0.020, 0.005 to 0.044,
27 of 40) but not on abdomen (+0.001) or pooled.

## How this reads under the fixed rules

* At equal member count, the wider published range gave **no established gain**
  over TrueMargin's range on two organs neither method had seen.
* The plan's first reading ("the lung gap was member count") needs `offset50`
  to beat `offset9`. Pooled, that was not established, so this run does not
  show that member count explains the gap either. The liver-only gain and the
  point estimates (0.501 to 0.539 to 0.556) point that way but are not a claim.
* Rank against the published method is stated from `translation50` minus
  `offset9`, the configurations each side ships: **TrueMargin as shipped ranks
  second**, behind the translation family, on these organs as on lung
  (+0.028 here, +0.035 on lung).
* What is new: TrueMargin with 50 members is not shown to differ from the
  published method at 50 members. Whether shipping more members closes the gap
  is a question for a fresh, pre-specified test, not this one.

## Limits

* One network (uniGradICON), two organs, 70 cases.
* Ranking is not accuracy; accuracy did not differ between the 50-member arms.
* "No established difference" is not equivalence; the primary interval allows
  a gap of up to 0.027 in rho.

## Post hoc sensitivity: resampling by patient (22 December 2026)

This was added after the result and is not part of the frozen plan. The primary
above stays as reported.

The two sets share patients. The abdominal set's README lists 25 of its scans
as also in the liver set, and identical fixed-image headers link three more
pairs. The intervals above resample cases, so a patient who appears twice counts
twice. Here the same stored per-case values are resampled by patient instead:
the same median, the same seed and 10,000 replicates. Script:
[`scripts/patient_cluster_sensitivity.py`](../scripts/patient_cluster_sensitivity.py).
Numbers: [`patient_cluster.json`](../results/size_matched_equivariance/patient_cluster.json).
With case resampling, the script reproduces the intervals above exactly.

The 70 cases come from 45 patients if only the table links are used, and from
42 patients if the header links are added.

| Comparison, pooled | By case (as reported) | By patient, table + header (42) | By patient, table only (45) |
|---|---|---|---|
| `translation50` minus `offset50` (primary) | -0.007 to 0.027 | -0.003 to 0.030 | -0.005 to 0.030 |
| `offset50` minus `offset9` | -0.002 to 0.019 | -0.002 to 0.020 | -0.002 to 0.019 |
| `translation50` minus `offset9` | 0.003 to 0.042 | 0.007 to 0.042 | 0.004 to 0.042 |

Every verdict is unchanged, including the two liver index-base readings and the
per-organ results (`patient_cluster.json`). Shared patients do not change any
conclusion of this test.
