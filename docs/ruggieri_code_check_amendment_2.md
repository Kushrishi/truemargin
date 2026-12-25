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
| ldq case25 forward | 59acefb | identical, npz file hash too |
| liv case1 forward | f59324d | identical, npz file hash too |
| abd case30 forward | f59324d | [PENDING] |

If abd case30 is not identical, this amendment is withdrawn unmerged and nothing is
deleted before the GitHub rerun is scored.

## Change 1: the one retry runs on the desktop, and no GitHub rerun is ever made

* Run 51627151279 is never re-run on GitHub, in whole or in part. Its first attempt is
  the only GitHub attempt. The regeneration workflow's one-run guard is unchanged.
* The one allowed retry (Amendment 1, Order step 2) is a desktop continuation. It covers
  exactly the register jobs that ended without output in that attempt, by cohort, case
  and direction. The list is written from the run's job list into
  `results/ruggieri_regenerated_desktop/RETRY_LIST.json` before the first retry job
  starts. Each job is tried once. A job that fails again ends as failed. It is not
  tried a third time.
* Each retry job uses the isolated desktop environment that passed the exact-match test
  for its commit (59acefb for Lung-DIR-QA and POPI, f59324d for abdomen and liver). It
  runs the same commands as the workflow's register step: the commit's synthetic tests,
  then `scripts/open_lung_elastix_case.py register`, with threads at the code's 4. It
  writes the same SHA-256 and provenance files.
* The timing rule is unchanged. The retry waits until the POPI host answers, as in the
  run notes (PR 245). There is no other POPI source and no change to the floor.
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
* From now on, no Lung-DIR-QA scan or field goes into a public artifact.

## Change 3: which cases the code check runs off Actions

The offline set is:

* Lung-DIR-QA cases 1 to 17, whose fields are no longer public; and
* every case whose forward field comes from the desktop retry, which never had a public
  forward field.

It is written to `results/ruggieri_code_check_offline/OFFLINE_CASES.json` before the
check starts, and never changed after any check output exists.

* The Actions check (`ruggieri-code-check.yml`, dispatched once with
  `fields_run=51627151279`) runs the case jobs for every other case, unchanged. Its
  matrix leaves out the offline set. It runs no summary.
* The offline set runs in the project's cloud container, one case at a time. Each case
  runs the same three steps as the Actions case job (`inputs`, their `sigma`, `case`),
  with the same scripts at the same commit of `main`. It uses the same pinned
  environments: Python 3.12.14 with `requirements-m6.txt`, and Python 3.11.x with
  `.github/ruggieri_their_env.sh`, where x is the patch version that Actions'
  `setup-python "3.11"` resolves, as recorded by the Actions run. Its forward field
  comes from the private copy, which must match its recorded SHA-256 or the case stops.
  Each case's output json is saved to private project storage as soon as it is written.
  A lost container repeats only cases with no saved output. A finished case is never
  run again.
* The summary runs once, in the container, after every Actions case job and every
  offline case has ended. It uses the frozen commands from the summary job:
  `export-calibration`, their `calibration`, then `summary` with `--regenerated-records`.
  Its inputs are the union of the Actions check's `ruggieri-check-*` artifacts and the
  offline outputs, with the records from both manifests. It writes the same files and
  pushes them to `ruggieri-code-check-results-<actions run id>-offline`. `RUN.json` also
  records the offline set, the machine and every input's SHA-256.
* The frozen rule holds: the first summary to complete is the result. The Actions
  workflow can no longer produce a summary on dispatch, so this summary is the only one.

## Environment match, shown without check output

Before any offline case runs, the container runs the frozen synthetic job (their sigma
on the made-up phantom, `ruggieri_code_check_theirs.py synthetic`). Its `synthetic.npz`
arrays must be byte-identical to those of the same job on Actions. The pull-request run
of this amendment prints their SHA-256. Our side's environment must match the `pip
freeze` that the Actions case jobs record. If either differs, no offline case runs, and
this is reported before any check output is read.

## What the paper may say

The paper sentence is unchanged. The methods add: "For licence reasons, fields of 17
cases and the registrations rerun after download failures were kept off public storage.
Those cases were checked on a private machine with the same code and pinned
environments, after an exact-match test."

## Running

    # first pass of run 51627151279 complete; private copies verified; records hashed
    delete elx-fields-ldq-case{1..17}-{forward,reverse} artifacts of run 51627151279
    # when the POPI host answers: the desktop retry and scoring (Change 1)
    # then, from main: ruggieri-code-check.yml, fields_run=51627151279 (Actions set)
    # and the offline set plus the one summary in the container (Change 3)
