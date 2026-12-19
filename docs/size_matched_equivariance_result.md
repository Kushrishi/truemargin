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
  is a question for a fresh, pre-registered test, not this one.

## Limits

* One network (uniGradICON), two organs, 70 cases.
* Ranking is not accuracy; accuracy did not differ between the 50-member arms.
* "No established difference" is not equivalence; the primary interval allows
  a gap of up to 0.027 in rho.
