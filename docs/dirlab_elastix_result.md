# DIR-Lab expert-landmark result

**Status: complete under the [frozen protocol](dirlab_elastix_protocol.md)**
(with Amendment 1: case 7 out of the primary analysis). The run was on a private
machine at commit `7140b51`, with the analysis run once. Landmarks were first read on
2026-12-15 21:36 UTC. Records in `results/dirlab_elastix/`: `primary_9.json`
(cases 1 to 6 and 8 to 10), `all_10.json` (sensitivity, all ten) and `RUN.json`
(packet hashes, use terms). Images, landmark files and coordinates are not
published; these files hold summaries only. Data: DIR-Lab 4DCT, Castillo et al.
2009 (doi 10.1088/0031-9155/54/7/001) and Castillo et al. 2010 (doi
10.1088/0031-9155/55/1/018),
300 expert landmarks per case, T50 fixed and T00 moving.

## Primary: ranking (passes)

On 9 cases and 2,700 expert landmarks, the median within-case Spearman between
spread and landmark error is **0.57 (0.41 to 0.61)**. It is positive in all 9
cases (sign test p = 0.002), so the pre-set rule for "the spread ranks error on
expert landmarks" is met. All ten cases agree: 0.58 (0.48 to 0.61), 10 of 10.

Reported with it:

* **It does not beat inverse consistency.** ICE ranks at 0.45 and the paired
  difference is 0.003 (-0.004 to 0.19), so no difference is established. Spread
  was better in 6 of 9 cases.
* **Blind spots:** 31 landmarks in 8 of 9 cases are among a case's largest
  errors but its lowest spread (ICE 39, residual 79, displacement 123,
  Jacobian 141).
* Normalized AURC 0.36 (0 is perfect, 1 is random).

## Radius fitted on lung, applied unchanged (over-covers)

The 90% spread radius fitted only on Lung-DIR-QA covers **95.6% (92.8 to
97.9)** of DIR-Lab landmark errors per case, with the lowest case at 86.0% and a
median radius of 4.2 mm. The interval lies above 90%, so by the protocol's rule
the radius transfers, but it is conservative: it over-covers rather than
matching 90%. At 95% it covers 99.3%. The odd/even in-domain reference is not
quoted: its radius is not finite on five cases.

## Secondary analyses (none show a gain)

* **Learned bar versus constant**, same coverage: grouped radius 0.74 times the
  constant (log ratio -0.30, -0.87 to 0.59), no established gain.
* **Error predictor v2:** in millimetres no better than a constant (difference
  0.03 mm, -0.49 to 0.19). In ranking it beats ICE (+0.06, 0.03 to 0.11, 9 of
  9) but not the spread (+0.03, -0.05 to 0.06).
* **Closure test:** the share of flagged landmarks per case is not associated
  with case error (rho 0.31, -0.59 to 0.89). Case median ICE is (0.92). It
  missed the one case with a large miss.

## Accuracy, as context only

Mean TRE 2.74 mm (SD 1.46) against 8.18 mm before registration (Learn2Reg-style
summary). Published lung-tuned methods report lower errors on these cases; this
run used the 2 mm grid and the lung study's elastix settings unchanged, so it is
not a bid for the DIR-Lab leaderboard.

## What this shows and does not show

It shows that the spread's ranking of error, first seen on registration-assisted
landmarks, holds on independent expert landmarks from another centre, and that
the lung-fitted radius does not under-cover there. It does not show that the
spread beats a simple round-trip check, that the learned parts add anything on
this data, or anything beyond ten 4DCT cases from one centre.
