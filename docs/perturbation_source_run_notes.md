# Perturbation source study: run notes

Infrastructure notes for `docs/perturbation_source_protocol.md`. Nothing here
changes a case, arm, setting or analysis.

* 2026-12-24, run 51513690679: every job stopped before loading a case (runner
  called `prepare_case` under the wrong name); fixed in PR 222, no value existed.
* 2026-12-24, run 51523458396 (from f3b4b82): with 20 jobs reading the Lung-DIR-QA
  archive on Zenodo at once, Zenodo answered 403 to some jobs on every attempt
  (six spaced attempts, then one more try ten minutes later). Those jobs left no
  record. Before using the protocol's one rerun of failed jobs, the downloads were
  made reliable, written before any record of that run was opened:
  `.github/workflows/perturbation-source-fill.yml` runs only the (case, arm) jobs
  whose record is missing from that run. One job fetches each needed file once, one
  at a time, with a minute between files, into a copy kept for one day; the missing
  jobs (at most 5 at a time) read that copy through `TRUEMARGIN_LDQ_CACHE`, and each
  still checks every file's SHA-256 against the saved ensemble record. This fill
  run is the one rerun. Its comparison uses the records of both runs and counts any
  job still without a record as a lost case, under the protocol's rule. The
  original workflow's own comparison job did not run, because not all its jobs
  succeeded.
* 2026-12-24, fill run 51582092360 (from 0ead813): the 10 missing jobs all wrote a
  record; the aggregate job committed 87 records and `compare.json` to branch
  `perturbation-source-study` (fe717de). No case was lost.
