# Ruggieri code check, Amendment 2: Lung-DIR-QA cases 1 to 17 checked from private storage

DRAFT, 25 Dec 2026. Not merged until Kush chooses it. Once merged it is frozen, and it
is merged before any code-check result exists. It amends
`docs/ruggieri_code_check_protocol.md` (PR 223) and
`docs/ruggieri_code_check_amendment_1.md` (PR 231). Everything not named here stays as
frozen. The change is only where files are kept, which machine runs 17 case checks and
the summary, which attempt's copy of an identical record is read, and when public
fields are deleted. The method, data, cases, thresholds,
grades, coverage floors, outcomes and paper sentence are unchanged. A separate AI
session in this project read the first draft (PR 249) and its fixes. That reading is
internal, not an outside review.

## Why

Lung-DIR-QA cases 1 to 17 come from EMPIRE10 (Lung-DIR-QA `data_parameters.xlsx`;
Criscuolo et al., Med Phys 2024). EMPIRE10's rules bar giving out "the downloaded data
sets or any data derived from these data sets". The Zenodo release we used says
CC BY 4.0 and does not mention EMPIRE10. Until the dataset authors settle this, we treat
displacement fields of those cases as derived data that must not be public. Amendment 1
already said fields are "not put anywhere public unless each dataset's licence allows
sharing derived displacement fields". Its workflow still uploaded them as Actions
artifacts of this public repository (run 51627151279). This amendment ends that.

As frozen, the code check's case jobs download each forward field from that run's
artifacts. So, without this amendment, the fields of cases 1 to 17 could be deleted
only after the check's case jobs had run, which is after the one rerun. That rerun
waits for the POPI host and may not happen before late January 2027. Deleting them
without a change would leave the check unfinished.

## What was tried first, and failed

The first version (PR 249, closed unmerged) moved the one retry to Kush's desktop, if an
exact-match test passed. The test was fixed before it ran (commit 1c9df26,
`docs/ruggieri_desktop_equivalence_test.md` on branch `ruggieri-desktop-equivalence`).
Its rule was byte-identical output in all three cases, with no tolerance and no retest.
Lung-DIR-QA case 25 and liver case 1 were identical. Abdomen case 30 was not. So the
retry stays a GitHub rerun, as Amendment 1 says, and this version has no desktop step.
The run notes (PR 250) record the failure.

## Change 1: which public fields are deleted, and when

* Attempt 1 of run 51627151279 ended on 25 Dec at 10:12 UTC. All 426 of its artifacts
  are in private project storage, and each zip matches GitHub's SHA-256 digest. The 30
  field artifacts of cases 1 to 17 also have a second private copy outside the shared
  folder, and all 30 match. These public fields cover all 17 cases: 13 in both
  directions, and cases 3, 15 (forward only) and 4, 5 (reverse only).
* Attempt 1's manifest (branch `ruggieri-regenerated-51627151279-1`) marks 28 cases as
  not complete in both directions. Their register or score jobs failed, mostly on
  Zenodo 403s and the POPI host, and they are the cases the one GitHub rerun
  (Amendment 1, Order step 2, unchanged) completes. The rerun's score jobs read each
  case's fields from the run's artifacts. Of the cases 1 to 17 fields, they still need
  the 8 artifacts of the incomplete cases among them: ldq case10 and case11 in both
  directions, case3 and case15 forward, and case4 and case5 reverse.
* As soon as this amendment is merged, the other 22 public field artifacts of cases 1 to
  17 are deleted. The list, with artifact ids and digests, is fixed in
  `results/ruggieri_code_check_offline/DELETE_KEEP.tsv` and was checked independently.
* The 8 kept artifacts, and the fields the rerun uploads for cases 1 to 17 (cases 3, 4,
  5 and 15, which EMPIRE10 rules cover too), are deleted as soon as the rerun's manifest
  job ends and a private copy of the rerun's artifacts has been checked. A rerun uses
  the original run's workflow file, so its uploads can't be kept private.
* Fixed end date: if the rerun has not completed by 22 Jan 2027 (UTC), the remaining
  public fields of cases 1 to 17 are deleted that day anyway. The check is then run and
  reported under its existing rules, with the cases that lack a complete field or record
  counted as unchecked. The GitHub limit for a rerun, about 23 Jan, would end the wait
  at about the same time.
* Where each record comes from, fixed now from attempt 1's manifest: the 70 cases that
  attempt 1 left complete in both directions use attempt 1's record, from the checked
  private copy. The 28 others use the rerun's record. This is needed because the rerun
  re-scores every case, and for a case whose fields were deleted it would overwrite a
  good record with an incomplete one. As frozen, the 70 complete cases would have used
  the rerun's re-score. That is the same frozen score code on the same fields, so the
  two can differ only in the last bits from the runner's CPU (see below). The same rule
  picks each offline case's forward field: attempt 1's, if attempt 1 made it, else the
  rerun's.
* From now on, no Lung-DIR-QA scan or field goes into a public artifact.
* Records, provenance and checksums contain no pixels and no coordinates, so they stay.
  Per-landmark values also stay public, as `results/open_lung_elastix/cases` already
  does for all cases, until the dataset authors answer. If Kush decides they must be
  private, the offline outputs of cases 1 to 17 go to private storage, and the public
  results branch carries only counts and grades for them.

## Change 2: which cases run off Actions

* The offline set is exactly Lung-DIR-QA cases 1 to 17
  (`results/ruggieri_code_check_offline/OFFLINE_CASES.json`). Every other case,
  including the retried POPI, abdomen and liver cases, is checked on Actions from the
  run's public artifacts, unchanged.
* The Actions check (`ruggieri-code-check.yml`, dispatched once from `main` with
  `fields_run=51627151279`) runs the case jobs for the other 81 cases. Its matrix leaves
  out the offline set, and it runs no summary. Its gate now also refuses to start in
  three cases:
  * if another dispatch's case jobs already started (the cancelled 51596860156 and
    refused dispatches don't count);
  * if run 51627151279 is past attempt 2;
  * if any public field artifact of cases 1 to 17 remains, which keeps the order of
    Change 1.

  Each case job also writes an environment record (`python -VV`, CPU, both `pip
  freeze`s) beside its output. At most one "re-run failed jobs" attempt of the check is
  made, and only before the summary. Amendment 1's artifact gate (Order step 3) covers
  only these 81 cases. For the offline set, the SHA-256 checks below replace it.
* The offline set runs in the project's cloud container, one case at a time, with
  `scripts/ruggieri_code_check_offline.sh`. Each case runs the same three steps as the
  Actions case job (`inputs`, their `sigma`, `case`), with the same scripts at the
  Actions run's commit. The environments are built to match the Actions record (below).
  The forward field comes from the private copy and must match its recorded SHA-256, or
  the case stops. Each case's output is saved to private project storage as soon as it
  is written. A failed case is logged, and the next one runs. Failed cases get one
  rerun, matching the protocol's one unchanged rerun, and then count as unchecked. A
  finished case is never run again.
* The summary runs once, in the container, after every Actions case job and every
  offline case has ended. It uses the frozen commands of the summary job
  (`export-calibration`, their `calibration`, then `summary` with
  `--regenerated-records`). Before it runs, the script checks four things through the
  GitHub API:
  * the Actions run is the only dispatch whose case jobs started;
  * it is on `main`, at the same commit, completed, at most at attempt 2;
  * run 51627151279 is at most at attempt 2;
  * the Actions and offline outputs are disjoint and together cover the planned cases,
    with failures counted as unchecked.

  It downloads the Actions case artifacts itself and checks their digests. Its records
  come from attempt 1 or the rerun as fixed in Change 1, from the checked private
  copies.
  It writes the same files, pushes them to
  `ruggieri-code-check-results-<actions run id>-offline`, and records every input's
  SHA-256 in `inputs.sha256`.
* The frozen rule holds: the first summary to complete is the result. The Actions
  workflow can no longer produce a summary on dispatch, so this summary is the only one.

## Environment match, shown without check output

Found while drafting (25 Dec, made-up phantom only): our `sigma_h` is not bit-identical
across CPUs. With the same `pip freeze`, a pull-request run on an AMD EPYC 7763 runner
(no AVX-512; job 159979249460, commit e423aea) gave SHA-256 1f305b2d…. A run on an EPYC
9V74 (AVX-512), and this container (Intel Xeon, AVX-512), both gave 2c810708…. With
numpy's AVX-512 paths turned off (`NPY_DISABLE_CPU_FEATURES="AVX512_SPR AVX512_ICL
X86_V4"`), the container gave 1f305b2d…. Their code's sigma (9dce0038…) was the same on
both runners. The Actions runner pool mixes CPUs with and without AVX-512 (see the
provenance of run 51627151279). So this last-bit difference already exists between
Actions case jobs, and it is far below the 0.001 grade tolerance. Both implementations
always run on the same machine and the same arrays, so it mostly cancels in the grade.

Before any offline case runs:

1. Both environments are built from pip constraints taken from the Actions case jobs'
   environment records, downloaded and checked against their digests. All records must
   agree apart from the CPU line. Both `pip freeze`s must then match exactly, and so
   must the Python version numbers (3.12.14, and 3.11.x as resolved by Actions, 3.11.18
   on 25 Dec). The container has 4 cores, like the runners. No thread setting is
   changed.
2. The script pins both sides to the AVX2 path (numpy as above, torch with
   `ATEN_CPU_CAPABILITY=avx2`). It runs the frozen synthetic job (their sigma on the
   phantom) and our `sigma_h` on the same phantom. Every array must be byte-identical to
   the reference hashes from the EPYC 7763 run above.

If either fails, no offline case runs, and the failure is reported. No check output is
read before both pass.

## What the paper may say

The paper sentence is unchanged. The methods add: "For licence reasons, the fields of 17
cases were kept off public storage, and those cases were checked on a private machine
with the same code and pinned environments."

## Running

    # 1. Kush chooses this amendment; it is merged; the 22 DELETE rows are deleted
    # 2. when the POPI host answers: the one GitHub rerun of run 51627151279 (Amendment 1)
    # 3. after its manifest job (or on 22 Jan 2027 at the latest): copy and check the
    #    rerun's artifacts privately, then delete every remaining public field artifact
    #    of Lung-DIR-QA 1 to 17
    # 4. from main: ruggieri-code-check.yml, fields_run=51627151279 (the other 81 cases)
    # 5. in the container, scripts/ruggieri_code_check_offline.sh:
    #    env, synthetic, fields, records, cases (then cases --rerun-failed once), summary
