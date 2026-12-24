# Ruggieri code check, Amendment 1: regenerated inputs

Amends `docs/ruggieri_code_check_protocol.md` (frozen in PR 223). Written on
2026-12-24 and frozen when merged, before any regenerated field or value exists.
Everything not named here stays as frozen. Checked twice by an internal review (v1,
then v2 with its fixes); this is an internal review, not an outside one.

Scope decision: Kush chose option A, all 98 cases, on 24 Dec 2026 at 16:28 UTC, before
regeneration. The choice is not switched later.

What this check is: a test of implementation fidelity (does our sigma_h code give the
same values as their released code on the same arrays). Registration reproducibility
(does our nine-member ensemble give the same answer when rerun) is reported
separately and never mixed into that grade. Neither is outside validation, and
neither is a fresh confirmatory test of TrueMargin against their method.

## Why

The frozen plan reads the saved forward mean fields from lung run 49253592803 and
abdomen and liver run 49440826587. Those field artifacts had 7-day retention
(`open-lung-elastix-study.yml` line 95, `abdomen-liver-elastix-study.yml` line 110) and
expired about 21 to 22 Dec, before the plan was written. The plan and its review both
assumed they still existed. Run 51596860156 (24 Dec 13:41 UTC) found no field
artifacts. Seven case jobs failed with "no complete forward field", and the run was
cancelled. It is kept as a record, has no result and is never used. No case was
compared, and their code ran on no real input.

The seed-versus-offset run (51523458396 plus fill 51582092360) saved only per-landmark
records, not fields, so it covers none of this check. The thresholds below were not
set from it. 0.05 mm is that plan's existing reproduction tolerance, and 0.99 is the
frozen plan's Spearman floor. After the first draft of this amendment, that run's
result landed (PR 226): the rerun planned arm matched the saved Lung-DIR-QA ensemble
exactly (0.0 mm in all 29 cases). That changes no rule here. It suggests the
regenerated Lung-DIR-QA fields will equal the originals, and it says nothing about
POPI, abdomen or liver.

## Order

1. Scope fixed (above).
2. One regeneration run of `.github/workflows/ruggieri-fields-regenerate.yml`, started
   by hand from `main`. Jobs that end with no output get one unchanged rerun (a rerun
   attempt of the same run). The workflow refuses to start if any earlier run of it
   exists, so the fields are never regenerated a second time.
3. The code check (`ruggieri-code-check.yml`) then starts, whatever the reproduction
   looks like. Its `fields_run` input accepts only that single regeneration run. It
   refuses to start if the run has not completed, if no regenerated artifact is
   available, or if any artifact expires within three days.
4. The frozen rule still holds: the first check run whose summary job completes is the
   result. A later run never replaces it.

## Change 1: regenerate the inputs with the original study code

The head-to-head compare reads case records (landmark error, disagreement,
round-trip ICE) as well as sigma_h, and keeps a landmark only if all four arms are
finite. So each case is registered again in both directions and rescored, exactly as
the original study did. That gives a full record and the forward mean field from the
same registrations.

Each register job checks out the commit that made the original records: 59acefb
(Lung-DIR-QA, POPI) or f59324d (abdomen, liver). It runs that commit's own synthetic
checks, `register` and `score` steps as written: Python 3.12.14, the same pins, the
same Par0049 nine-member ensemble, offsets, seeds and threads. Fields keep their
original artifact names. Infrastructure only: at most 4 parallel Lung-DIR-QA and POPI
jobs, because Zenodo refused 20 parallel downloads of the Lung-DIR-QA archive on 24 Dec.

## Change 2: durable storage, checksums and provenance

* Every field, record and provenance artifact is kept 90 days (not 7).
* Each job writes the SHA-256 of every file it saves, and its provenance: commit, run,
  runner image version, CPU model, Python and elastix versions, and `pip freeze`. The
  original workflows use `ubuntu-latest` and an unpinned `pip install --upgrade pip`,
  so unchanged code does not mean an unchanged environment.
* The last job writes `results/ruggieri_regenerated/MANIFEST.json` (each case's
  artifact ids, sizes, digests and expiry, and which are missing), the records, their
  checksums and the provenance, and pushes them to branch
  `ruggieri-regenerated-<run>-<attempt>`. That branch is a record and is never merged
  over existing results.
* After the run, the fields are copied to the project's private storage and checked
  against the manifest digests. They are not put anywhere public unless each dataset's
  licence allows sharing derived displacement fields. Checksums may be public.

## Change 3: grades and the reproduction report

* The per-case grade (matches, small differences, material, their error) uses only
  their code against ours on the same regenerated arrays. The frozen condition "our
  rebuild within 0.001 (or 0.01) of the stored head-to-head values" is removed from
  the grade.
* Reproduction is reported per case, beside the grade, with no effect on it. Stored
  against regenerated: largest and median gap and Spearman for our landmark sigma_h,
  for landmark error (mm) and for disagreement (mm), plus the largest gap in member
  mean displacement (mm).
* A case's reproduction is labelled "material" if its member mean displacement
  differs by more than 0.05 mm, or the Spearman between stored and regenerated
  landmark sigma_h or landmark error is below 0.99, or it has no regenerated forward
  field. The gaps in sigma_h, error and disagreement are descriptive. The label
  describes the case only. No analysis depends on it.

## Change 4: partial regeneration

If a case's forward registration succeeds but its reverse fails after the one rerun:

* the case is still graded, and counts as checked, because the code check needs only
  the forward field;
* it has no full record, so it is left out of every regenerated compare and named;
* in every regenerated compare, "a different verdict or rank from the original" is
  judged against the original compare restricted to the same cases (computed from the
  stored records and stored sigma_h), with the full original shown beside it.

A case whose forward registration fails after the one rerun counts as unchecked, under
the frozen "not established" rules.

## Change 5: what runs after the grades

* Calibration check: unchanged. It reads the stored arrays.
* Always, for every cohort: the unchanged frozen compare on the regenerated records,
  with our regenerated sigma_h, and the original restricted to the same cases.
* If the overall grade is small differences or materially different: the same compare
  on the regenerated records with their sigma_h. The implementation effect is the
  difference between this compare and the one with ours. The original is kept.
* If the regenerated compare with ours gives a different verdict or rank from the
  original on the same cases, that is a finding about how repeatable our registration
  is on shared runners, not about their code. It goes to the coordinator at once and
  to the paper thread, and the paper says the head-to-head inputs did not fully
  reproduce on rerun. It does not by itself replace the stored head-to-head, which
  stays the reported result.
* Frozen rule kept: if the implementation effect changes a verdict or rank, the paper
  and every public claim citing it are corrected, through the paper thread and the
  presence thread.
* "Matches: nothing is rerun, the head-to-head stands" now means that the compare with
  their values is not run. The regenerated compare with ours is still reported. The
  head-to-head stands without comment only if no case's reproduction is material.
* The "not established" rules are unchanged and apply to the regenerated inputs.

## What the paper may say

"On N of our 98 cases (all four cohorts), our reimplementation gave the same sigma_h
as their released code (v1.0.0), within 0.001, on registrations we reran for this
check rather than the ones the head-to-head used. Our own ensemble's rerun differed
materially in K cases." Otherwise the measured difference and its effect on the
head-to-head, corrected as frozen. In every case, this is described as a check of our
implementation. It is not outside validation, and not a new test of which method is
better.

## Cost

Runner time, from the successful register jobs of the original runs (both
directions): 61.7 h for Lung-DIR-QA and POPI (68 jobs), 164.7 h for abdomen and liver
(128 jobs), plus under 3 h of scoring each. In total about 230 runner-hours, and about
20 to 25 h of wall time. The repository is public, so standard runners cost no money.

## Running

    # once, from main, after this amendment is merged
    gh workflow: ruggieri-fields-regenerate.yml (no inputs)
    # after it completes (and its one rerun of failed jobs, if any)
    gh workflow: ruggieri-code-check.yml, input fields_run=<that run id>

The code check's summary job also writes `reproduction.json` and
`head_to_head_amendment_1_<cohort>.json` beside the frozen outputs.
