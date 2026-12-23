# Abdomen and liver, step 1 result: liver registers well, abdomen does not

Run on 2026-12-21 and 22 under `docs/abdomen_good_registration_protocol.md` and
its Amendment 1. Tuning half only: 15 abdomen and 19 liver cases, eight settings,
272 registrations. All 272 completed. No test-half landmark was read.

Median over cases of the mean landmark error, in mm:

| Setting | Abdomen | Liver |
| --- | --- | --- |
| Par0049 (lung setting) | 9.45 | 5.41 |
| Par0049, mask | 7.89 | 3.31 |
| Par0049, affine | 9.84 | 5.75 |
| Par0049, affine, mask | 7.84 | 2.72 |
| Par0011 | 7.38 | 4.75 |
| Par0011, mask | 7.86 | 2.21 |
| Par0011, affine | **7.12** | 4.71 |
| Par0011, affine, mask | 8.10 | **1.83** |

**Liver: "good".** Par0011 with affine stage and liver mask, 1.83 mm against a bar
of 3.0 mm. Lower than the lung setting in 19 of 19 cases; 15 of 19 are at or under
3 mm (range 0.94 to 3.92 mm). Step 2 runs for liver.

**Abdomen: "stop".** The best setting, Par0011 with affine stage, reaches 7.12 mm.
That is 25% below the lung setting; the plan asked for 30% (6.62 mm) or 3.0 mm.
No setting among the eight registers these abdomens well. No case is at or under
3 mm (range 4.15 to 30.8 mm). Step 2 does not run for abdomen.

Limits: the medians of the chosen settings come from the cases used to choose
them, so they are optimistic. The landmarks were already used in earlier tests.
This step says nothing about whether disagreement ranks error.

One job was stopped by the system for lack of memory and run again, as Amendment 1
allows. Eight Par0011 crashes happened in the check before this run, with the
unamended threading.

Files: `results/abdomen_good/step1.json` (selection), `tune/` (one record per
registration), `masks/` (mask records and hashes), `step1_jobs.jsonl` (every job,
with exit codes), `RUN.json` (machine and versions).
