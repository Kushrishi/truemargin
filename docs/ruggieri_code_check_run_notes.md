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
