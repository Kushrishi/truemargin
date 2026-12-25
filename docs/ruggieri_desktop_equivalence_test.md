# Desktop equivalence test for the Ruggieri regeneration retry (fixed 25 Dec 2026, before any desktop run)

Purpose: decide whether the one allowed retry of the failed registrations of run
51627151279 (Amendment 1) can run on Kush's desktop instead of as a GitHub rerun,
without changing the method. Kush approved this test and the install (25 Dec 05:58 UTC).
This test uses no code-check output and reads no Ruggieri result.

## Test cases (all succeeded in run 51627151279; none from EMPIRE10)
| Case | Commit | Original job CPU | Reference files |
| --- | --- | --- | --- |
| ldq case25 forward (TCGA-LUSC) | 59acefb89cb48a186249f83d2c2f5c990775c66c | AMD EPYC 9V74 | npz 9cdb59d3fcbc31207a0873a94a9cb3957ae7ffa2280ed82df04396571f49766b, json 49c107e86add0db39d2f70b916aa2ff3bd73256e0433ea0f4096c88d367dad21 |
| liv case1 forward | f59324d989f360c143758877cfefd109cb9cda1a | AMD EPYC 7763 | npz bf2d73cf67682c58b92f2373e6dcea19da31dc98f24097800076f8bd34faf9f0, json 813db3a5b1cb3b298dcef72dded689ab311eee966cb09cb3a885f558d0ce5a85 |
| abd case30 forward | f59324d989f360c143758877cfefd109cb9cda1a | AMD EPYC 9V45 | npz 31aa5a267efb5b5491f25dade4750cf41d13b0f34a0f0c1e06a1d126581b4d66, json 626e298716b5261593e8a53acfe6f47c7310288fd34d209a2fb8e203b034ad67 |

Reference copies: /mnt/project-files/truemargin/ruggieri-regenerated/run-51627151279/ (zips checked against GitHub's sha256 digests, VERIFY.tsv).

## Environment (as the workflow's register job)
Separate folder and venv. Python 3.12.14. Checkout of the case's commit. Install exactly the
`pip freeze` recorded in that case's provenance file (regen-prov-<cohort>-<case>-forward.txt),
which includes itk-elastix 0.25.4, itk 5.4.8, SimpleITK 2.5.6. Run the commit's synthetic
tests (`tests` from the workflow matrix), then
`python scripts/open_lung_elastix_case.py register --cohort C --case K --direction forward --out fields --workdir W`.
Threads stay at the code's value (4). Nothing in the code or settings is changed.

## Pass rule (all three must pass)
1. In the npz, `u_mean` and `sigma` have the same shape and dtype and are byte-for-byte equal to
   the reference arrays (raw array bytes). A different npz file hash alone, from zlib, is not a failure.
2. The json is identical to the reference after removing `seconds` and `member_seconds` (run times).
Anything else, including a difference of one bit, is a FAIL. There is no tolerance and no retry
of the test. On FAIL: drop the desktop continuation, delete nothing, keep the GitHub rerun
(fields deleted after it is scored).

Also recorded, not part of the rule: npz sha256 match, CPU model, glibc, run time.
