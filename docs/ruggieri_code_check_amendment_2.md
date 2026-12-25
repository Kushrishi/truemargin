# Ruggieri code check, Amendment 2: private storage for licence-restricted fields

DRAFT, 25 Dec 2026. It is frozen once merged, and it is merged before any code-check
result exists. It amends `docs/ruggieri_code_check_protocol.md` (PR 223) and
`docs/ruggieri_code_check_amendment_1.md` (PR 231). Everything not named here stays as
frozen. The change is only about where files are kept and which machine runs a job. The
method, data, cases, thresholds, grades, coverage floors, outcomes and paper sentence
are unchanged. An internal reading by a separate AI session checks this draft. That is
not an outside review.

## Why

Lung-DIR-QA cases 1 to 17 come from EMPIRE10 (Lung-DIR-QA `data_parameters.xlsx`, and
Criscuolo et al., Med Phys 2024). EMPIRE10's rules bar giving out "the downloaded data
sets or any data derived from these data sets". The Zenodo release we used says
CC BY 4.0 and does not mention EMPIRE10. Until the dataset authors settle this, we treat
displacement fields of those cases as derived data that must not be public. Amendment 1
already said fields are "not put anywhere public unless each dataset's licence allows
sharing derived displacement fields". Its workflow still uploaded them as Actions
artifacts on this public repository (run 51627151279), which any signed-in GitHub user
can download. This amendment fixes that. The licence facts are in the project's private
notes (25 Dec).

Kush's decisions (25 Dec 2026): remove the public fields early, and move the one
allowed retry of the failed registrations to his desktop (05:58 UTC), if an exact-match
test passes first.

A GitHub rerun can't be used once the fields are deleted. "Re-run failed jobs" re-runs
every `score` job of run 51627151279, because `score` needs both register jobs. Each
score job downloads its fields with `continue-on-error: true`, so with the fields gone it
would score "target_incomplete" and overwrite the good first-pass record
(`overwrite: true`). A rerun also uses the original run's workflow file, so no edit can
change that.

## Exact-match test (fixed before it ran)

Plan: `docs/ruggieri_desktop_equivalence_test.md`, pushed in commit 1c9df26 at 05:59 UTC
on 25 Dec, before any desktop run. Three finished, non-EMPIRE10 forward registrations
were redone on the desktop (AMD Ryzen 7 9800X3D, WSL2, glibc 2.39). The desktop used
Python 3.12.14 and the exact `pip freeze` from the run's provenance. The pass rule was
byte-identical `u_mean` and `sigma`, plus the json identical once run times are removed.
There was no tolerance.

| Case | Commit | Result |
| --- | --- | --- |
| ldq case25 forward | 59acefb | identical; json-minus-times e8bba92f…, npz file 9cdb59d3… both equal the reference |
| liv case1 forward | f59324d | identical; json-minus-times 9d2901b9…, npz file bf2d73cf… both equal the reference |
| abd case30 forward | f59324d | [PENDING] |

The plan's "all three must pass" means both rules, for all three cases. If abd case30 is not identical, this amendment is withdrawn unmerged and nothing is
deleted before the GitHub rerun is scored.

## Change 1: the one retry runs on the desktop, and no GitHub rerun is ever made

* Run 51627151279 is never re-run on GitHub, in whole or in part. Its first attempt is
  the only GitHub attempt. The regeneration workflow's one-run guard is unchanged.
* The one allowed retry (Amendment 1, Order step 2) is a desktop continuation. It covers
  exactly the register jobs that ended without output in that attempt, by cohort, case
  and direction. The list is written from the run's job list into
  `results/ruggieri_regenerated_desktop/RETRY_LIST.json` (`{"jobs": [{"cohort", "case",
  "direction"}]}`) before the first retry job starts. Each job is tried once. A job that fails again ends as failed. It is not
  tried a third time. "Tried" means the register command ran to its end, with or without
  output. A run cut off by the machine (power, Windows or WSL restart, a pause that is
  killed) before the command ends is not a try, and is restarted from nothing. The log
  says which happened.
* Each retry job uses the isolated desktop environment that passed the exact-match test
  for its commit (59acefb for Lung-DIR-QA and POPI, f59324d for abdomen and liver). It
  runs the same commands as the workflow's register step: the commit's synthetic tests,
  then `scripts/open_lung_elastix_case.py register`, with threads at the code's 4. It
  writes the same SHA-256 and provenance files.
* The timing rule is unchanged. The retry waits until the POPI host answers, as in the
  run notes (PR 245). There is no other POPI source and no change to the floor. The
  GitHub 30-day limit used to end that wait; this amendment keeps the same end date. If
  the host has not answered by 22 Jan 2027, the retry runs on that day with whatever
  answers, and the frozen floors apply. Kush's choice under the run notes, if the host
  stays down, is still his before that date.
* After the retry, every case with a retried direction is scored once with the original
  `score` command for its commit. The other direction comes from the verified private
  copy. That record replaces the case's first-pass record for this check, as a GitHub
  rerun would have done. The first-pass record is kept beside it.
* The desktop writes `results/ruggieri_regenerated_desktop/MANIFEST.json` in the format
  of the workflow's manifest, with `run_attempt` set to `"desktop-continuation"` and
  each file's SHA-256 and location. It pushes that file with the records and provenance,
  but no fields, to branch `ruggieri-regenerated-51627151279-desktop`. The first-pass
  branch `ruggieri-regenerated-51627151279-1` is kept unchanged.

## Change 2: where fields are kept

* Before anything is deleted, every artifact of run 51627151279 is copied to the
  project's private storage. Each zip is checked against GitHub's SHA-256 digest, and
  each file against the job's own `.sha256`. The first-pass `MANIFEST.json`, records and
  checksums are also hashed and saved there.
* Then the public field artifacts of Lung-DIR-QA cases 1 to 17
  (`elx-fields-ldq-case{1..17}-{forward,reverse}`) are deleted. Records, provenance and
  checksums contain no pixels or coordinates, so they stay.
* Fields made by the desktop retry are never uploaded anywhere public.
* From now on, no Lung-DIR-QA scan or field goes into a public artifact. A field
  artifact that does not exist (a failed registration) is skipped when deleting.
* Per-landmark values stay public, as `results/open_lung_elastix/cases` already does for
  all cases: errors, spreads, sigma_h at landmarks, and the check's per-case outputs
  and reproduction values. They hold no pixels and no coordinates. Whether they count
  as derived data is still open with the dataset authors. If Kush decides they must be
  private, the offline outputs for cases 1 to 17 go to private storage and the public
  results branch carries only counts and grades.

## Change 3: which cases the code check runs off Actions

The offline set is:

* Lung-DIR-QA cases 1 to 17, whose fields are no longer public; and
* every case whose forward field comes from the desktop retry, which never had a public
  forward field.

It is derived mechanically, as Lung-DIR-QA 1 to 17 plus every forward entry of
`RETRY_LIST.json`, whether or not that retry succeeds. It is written to
`results/ruggieri_code_check_offline/OFFLINE_CASES.json` and merged with this amendment.
It is never changed after any check output exists. The draft lists 28 cases, from the
job list at 07:40 UTC on 25 Dec, and is rechecked against the final first-pass job list
before merging.

* The Actions check (`ruggieri-code-check.yml`, dispatched once from `main` with
  `fields_run=51627151279`) runs the case jobs for every other case, unchanged. Its
  matrix leaves out the offline set. It runs no summary. Its gate now also refuses to
  start unless it is the workflow's only dispatch whose case jobs started (apart from
  the cancelled 51596860156; a refused dispatch does not count),
  run 51627151279 is still at attempt 1, and branch
  `ruggieri-regenerated-51627151279-desktop` exists, so it starts only after the retry.
  Each case job also writes an environment record (`python -VV`, CPU, both `pip
  freeze`s) beside its output. At most one "re-run failed jobs" attempt of this run is
  made, before the summary. Amendment 1's artifact gate (Order step 3) covers only the
  Actions set; for the offline set, the SHA-256 checks below replace it.
* The offline set runs in the project's cloud container, one case at a time. Each case
  runs the same three steps as the Actions case job (`inputs`, their `sigma`, `case`),
  with the same scripts at the same commit of `main`. It uses the same pinned
  environments: Python 3.12.14 with `requirements-m6.txt`, and Python 3.11.x with
  `.github/ruggieri_their_env.sh`, where x is the patch version that Actions'
  `setup-python "3.11"` resolves, as recorded by the Actions run (3.11.18 on 25 Dec). Its forward field
  comes from the private copy, which must match its recorded SHA-256 or the case stops.
  Each case's output json is saved to private project storage as soon as it is written.
  A case that fails is logged as failed and the next case runs. Failed cases get one
  rerun, matching the protocol's one unchanged rerun, and after that count as
  unchecked. A lost container repeats only cases with neither a saved output nor a
  failure log. A finished case is never run again.
* The summary runs once, in the container, after every Actions case job and every
  offline case has ended. Before it runs, the script checks through the GitHub API that
  the Actions run is the only dispatch, on `main` at the same commit, completed, at
  most at attempt 2, and that run 51627151279 is still at attempt 1. It downloads the
  Actions case artifacts itself and checks their digests. It also checks that the
  Actions outputs and the offline outputs are disjoint and together cover the planned
  cases, with failures counted as unchecked. It uses the frozen commands from the summary job:
  `export-calibration`, their `calibration`, then `summary` with `--regenerated-records`.
  Its inputs are the union of the Actions check's `ruggieri-check-*` artifacts and the
  offline outputs. Its records folder holds all 98 first-pass records, each checked
  against its digest, with the desktop retry's records replacing those of retried
  cases. It writes the same files and
  pushes them to `ruggieri-code-check-results-<actions run id>-offline`. `RUN.json` also
  records the offline set, the machine and every input's SHA-256.
* The frozen rule holds: the first summary to complete is the result. The Actions
  workflow can no longer produce a summary on dispatch, so this summary is the only one.

## Environment match, shown without check output

Before any offline case runs:

1. Both environments are built with pip constraints taken from an Actions case job's
   environment record. Their `pip freeze` must then equal that record exactly, and
   the Python version numbers must match. All case jobs' records must agree, apart
   from the CPU line.
   `ruggieri_their_env.sh` pins only direct dependencies, so this also fixes the
   indirect ones. The container has 4 cores, like the runners, and no thread setting is
   changed on either side.
2. The container runs the frozen synthetic job, which is their sigma on the made-up
   phantom, and our `sigma_h` on the same phantom. Every array must be byte-identical
   to the hashes printed by this amendment's pull-request run on Actions.

Found while drafting (25 Dec, phantom only): our `sigma_h` on the phantom is not
bit-identical across CPUs. With the same `pip freeze`, the pull-request run on an AMD EPYC
7763 runner (no AVX-512) gave SHA-256 1f305b2d…, and this container (Intel Xeon with
AVX-512) gave 2c810708…. With numpy's AVX-512 paths turned off
(`NPY_DISABLE_CPU_FEATURES="AVX512_SPR AVX512_ICL X86_V4"`), the container gave 1f305b2d…,
the same as the runner. The Actions runner pool mixes CPUs with and without AVX-512
(see the provenance of run 51627151279), so this last-bit difference already exists
between Actions case jobs. It is far below the 0.001 grade tolerance. The offline
script therefore pins both sides to the AVX2 path (numpy as above, torch with
`ATEN_CPU_CAPABILITY=avx2`). The phantom reference hashes must come from an Actions
run on a CPU without AVX-512, and the run's CPU is recorded with them. Reference: job
159979249460 (commit e423aea, EPYC 7763): their sigma 9dce0038…, our sigma_h 1f305b2d….
A later run on an EPYC 9V74 (job for commit 9397113) gave the same sigma from their code
and 2c810708… for ours, which confirms that the difference comes from the runner CPU.

If either fails, no offline case runs, and this is reported. No check output is read
before both pass. Both implementations run on the same machine on the same arrays in
every case, so a small difference between machines would mostly cancel in the
ours-versus-theirs grade. The tests above are there so we don't have to rely on that.

## What the paper may say

The paper sentence is unchanged. The methods add: "For licence reasons, fields of 17
cases and the registrations rerun after download failures were kept off public storage.
Those cases were checked on a private machine with the same code and pinned
environments, after an exact-match test."

## Running

    # 1. first pass of run 51627151279 complete; every artifact copied privately and
    #    checked against GitHub's digests; first-pass manifest and records hashed
    # 2. delete elx-fields-ldq-case{1..17}-{forward,reverse} of run 51627151279
    # 3. when the POPI host answers (or on 22 Jan 2027): the desktop retry and scoring,
    #    RETRY_LIST.json and the desktop manifest branch (Change 1)
    # 4. from main: ruggieri-code-check.yml, fields_run=51627151279 (the Actions set)
    # 5. in the container, scripts/ruggieri_code_check_offline.sh:
    #    env, synthetic, fields, records, cases (then cases --rerun-failed once), summary
