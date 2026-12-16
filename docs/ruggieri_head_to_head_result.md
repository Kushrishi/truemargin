# Head-to-head with Ruggieri et al. 2026 on our cases: result

**Status: complete under the [frozen protocol](ruggieri_head_to_head_protocol.md).**
Run 49688962031, attempt 1, commit `e5b9b84`; all 100 jobs succeeded. Records:
`results/ruggieri_head_to_head/` (per-case sigma_h in `sigma_h/`, 98 cases;
`ldq.json`, `popi.json`, `abd.json`, `liv.json`). Every case passed the
landmark-error check against its record.

Arms are calibrated the same way (one scalar, LECE-minimising, 5 folds over
cases). LECE is in mm, pooled out of fold; rho is the median within-case
Spearman with landmark error.

## Primary: Lung-DIR-QA, landmarks with error up to 10 mm

29 cases, 30,839 landmarks.

| Error bar | LECE (mm) | Mean of fold LECEs (mm) | rho |
|---|---|---|---|
| Constant | 0.22 | 0.35 | - |
| Ruggieri sigma_h | 0.35 | 0.66 | 0.21 |
| TrueMargin spread | 0.66 | 0.71 | 0.62 |
| ICE | 1.92 | 1.89 | 0.58 |

Spread minus sigma_h: +0.31 mm (95% case bootstrap -0.05 to 0.34). **No
established difference.** Neither error bar has lower LECE than a constant, so
on this metric both are **not better than a constant** on lung. The zero-based
sensitivity reading gives the same picture (+0.31, -0.04 to 0.35).

## Secondary

| Cohort, 10 mm regime | Constant | sigma_h | spread | ICE | spread minus sigma_h |
|---|---|---|---|---|---|
| POPI (5) | 0.64 | 0.21 | 0.49 | 0.68 | +0.28 (0.00 to 0.47), sigma_h lower |
| Abdomen (26) | 0.29 | 0.47 | 1.75 | 4.38 | +1.28 (0.78 to 1.85), sigma_h lower |
| Liver (35) | 0.26 | 0.14 | 1.31 | 5.57 | +1.17 (0.70 to 1.57), sigma_h lower |

Liver holds under all three landmark readings (+1.03 to +1.17, every interval
above 0). On liver sigma_h is also below the constant under all three readings
(0.14 to 0.18 against 0.18 to 0.26); on abdomen it is not.

With all landmarks (no 10 mm limit) the order changes: no established
difference on lung (-0.38, -1.74 to 0.73), sigma_h lower on abdomen (+4.60,
0.47 to 5.40), spread lower on liver under all three readings (-9.0 to -15.2,
every interval below 0).

Ranking, by median within-case rho (descriptive; the protocol sets no test):

| | Lung | POPI | Abdomen | Liver |
|---|---|---|---|---|
| sigma_h | 0.21 | 0.18 | 0.35 | 0.12 |
| spread | 0.62 | 0.50 | 0.62 | 0.36 |

## Rank

On their own metric and regime, on our registrations: Ruggieri sigma_h has
lower LECE than TrueMargin's spread on abdomen and liver, and the two are not
separable on lung, the primary cohort. **TrueMargin ranks second on LECE.** On
lung and abdomen a calibrated constant beats both.

On ranking which landmarks are worse, the spread is ahead in every cohort
(0.62 against 0.21 on lung). sigma_h's lower LECE goes with a nearly flat map:
LECE scores a bar bin by bin, and a bar that hardly varies falls in few bins
and is scored mostly on its overall scale, as the constant shows. LECE alone
cannot say whether an error bar finds the bad landmarks.

## What this does not show

* Their registrations or their reported numbers; only their error bar on ours.
* Our matched-coverage error radius (M6), which is scored by coverage and
  width, not LECE.
* Whether sigma_h's rho differs from the spread's by more than chance; no
  interval was set for it in advance.
