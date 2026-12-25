# Desktop equivalence test: result (25 Dec 2026, about 08:45 UTC)

FAIL. The rule fixed in advance (TEST_PLAN.md; truemargin commit 1c9df26) needed all three
cases to be byte-identical, with no tolerance and no retest.

| Case | Original runner CPU | Desktop (Ryzen 7 9800X3D) | Result |
| --- | --- | --- | --- |
| ldq case25 forward (59acefb) | EPYC 9V74 | arrays, json (minus run times) and npz file identical | pass |
| liv case1 forward (f59324d) | EPYC 7763 | arrays, json and npz file identical | pass |
| abd case30 forward (f59324d) | EPYC 9V45 | u_mean, sigma, json and npz all differ | FAIL |

Hashes: reference/ and desktop_*.json in this folder. The size of the abd case30 difference
was not measured. Any later look at it is exploratory and does not change this result.

Consequence (as fixed in the plan and the draft Amendment 2): the desktop continuation is
dropped and Amendment 2 is withdrawn unmerged (truemargin PR 249 closed). Nothing is
deleted now. The one allowed retry stays a GitHub "re-run failed jobs" of run 51627151279,
still held until the POPI host answers. The public Lung-DIR-QA fields for cases 1 to 17 are
deleted as soon as that rerun's score and manifest jobs have finished, from verified private
copies (project files, plus a second copy on the desktop, 30/30 digests OK).
