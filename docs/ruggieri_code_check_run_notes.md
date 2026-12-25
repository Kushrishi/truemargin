# Ruggieri code check: run notes

Infrastructure notes for `docs/ruggieri_code_check_protocol.md` and
`docs/ruggieri_code_check_amendment_1.md`. Nothing here changes a case, setting,
threshold or analysis.

* 2026-12-24, run 51596860156: cancelled at 13:4x UTC with no result; the saved
  fields had expired (see Amendment 1). Never used.
* 2026-12-25, 04:40 UTC, regeneration run 51627151279 (from 4c08a36), still running:
  146 of 196 register jobs succeeded and 24 failed, all at download. 14 got Zenodo
  403s (Lung-DIR-QA, abdomen, liver), and all 10 POPI jobs timed out connecting to
  www.creatis.insa-lyon.fr. The host was also unreachable from elsewhere that night.
  This note was written after reading only job status and error lines; no
  registration value has been opened.
* Reading of the rerun rule, written before any rerun: Amendment 1 says "jobs that
  end with no output get one unchanged rerun (a rerun attempt of the same run)" and
  "its one rerun of failed jobs". That can be read as one attempt for the whole run,
  so it is treated that way: there is one "re-run failed jobs" attempt for the run,
  used once. It is not split into per-job reruns.
* Timing: the rule does not fix when the rerun happens. Because the POPI host is down,
  and a POPI floor below 90% would make the whole check "not established" for an
  infrastructure reason, the one rerun waits until the POPI host answers. GitHub
  allows reruns up to 30 days after the initial run, so until about 23 Jan 2027.
  Artifacts are kept 90 days. No other POPI source is used, and no floor changes.
  If the host stays down, the choice between waiting longer and accepting "not
  established" goes to Kush.
* Previous-attempt artifacts: artifacts belong to the run, not the attempt. The
  rerun's score and manifest jobs, and the code check's availability gate, list them
  through the run's artifact API. The gate refuses to start if a needed artifact is
  missing or expires within three days, so a missing first-attempt artifact would
  stop the check, not pass silently.

## 25 Dec 2026: licence-restricted fields and a desktop retry test that failed

* Lung-DIR-QA cases 1 to 17 come from EMPIRE10, whose rules bar giving out data derived
  from its scans. This run's field artifacts for those cases are public. Amendment 1
  said fields stay private unless the licence allows sharing. So, before any
  code-check result, every artifact of the run was copied to private storage and
  checked against GitHub's digests. The 30 field artifacts of cases 1 to 17 also have
  a second private copy, and all 30 match. The `ldq-cache` artifact of run
  51582092360, which held raw scans, was deleted.
* Kush chose to move the one retry to his desktop if an exact-match test passed. The
  test was fixed before it ran (commit 1c9df26, `docs/ruggieri_desktop_equivalence_test.md`
  on branch `ruggieri-desktop-equivalence`). It failed. Lung-DIR-QA case 25 and liver
  case 1 were byte-identical. Abdomen case 30 differed, both in its fields and in its
  record. The draft Amendment 2 (PR 249) was withdrawn unmerged, and the protocol is
  unchanged. Result file: `docs/ruggieri_desktop_equivalence_result.md` on that branch.
* Found while drafting, on a made-up phantom only: our `sigma_h` differs in the last
  bits between runners with and without AVX-512 (EPYC 7763 against EPYC 9V74), because
  of numpy's SIMD paths. Their code's output was the same on both. The difference is
  far below the 0.001 grade tolerance.
* What stays: the retry is the one GitHub "re-run failed jobs" attempt, held until the
  POPI host answers. The frozen code check reads forward fields from this run's
  artifacts. So the public fields of cases 1 to 17 are deleted only once the code
  check's case jobs have finished, unless a later amendment moves those cases off
  Actions. Fields from the rerun stay public until then too.
