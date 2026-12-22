# Is the AFIDs affine step repeatable? Plan (exploratory, spent data)

Written before anything below was run. Nothing here changes the frozen AFIDs
protocol, its workflow or its results.

## Why

The LHSCPD diagnosis run (51002338620) repeated the frozen SimpleITK affine
(`truemargin.afids.prealign`) on 12 subjects from the AFIDs test run
(50976768147). The mean fiducial error after the affine alone matched to within
0.005 mm on 8 LHSCPD subjects but changed by 2.11, 1.34 and 1.74 mm on SNSX
sub-C003, sub-C006 and sub-C008 (0.06 mm on sub-C001).

## What the records already settle

* Inputs: same image SHA-256 for every subject in both runs (fetch logs), same
  fiducial file hashes (test records), same template URL. The diagnosis run did
  not hash the template.
* Software: same runner image (ubuntu 24.04, image version 20261207.648) and
  SimpleITK 2.5.6 in both runs.
* Settings: same code path and fixed sampling seed (`AFFINE_SEED`). Neither run
  recorded the CPU count or the thread count.

So the change is not explained by inputs, versions or seed. The open candidates
are (a) run-to-run variation from multithreaded metric sums, (b) dependence on
the runner's CPU count or type, or (c) a template file that differed.

## Repeat

Subjects (all spent): SNSX sub-C001, sub-C003, sub-C006, sub-C008; LHSCPD
sub-107, sub-118, sub-127. Two GitHub runners (separate machines) each run, for
every subject:

1. the frozen `prealign` three times with SimpleITK's default thread count;
2. the same three times with the global default thread count set to 1.

Recorded per call: SHA-256 of the transform parameters and the mean fiducial
error after the affine alone (the frozen function returns only the transform).
Recorded per job: CPU count and model, SimpleITK's default thread count, the
SHA-256 of the template and of each image and fiducial file.

## How it is read (fixed now)

* Default threads differ within a job, and one thread does not: the cause is
  thread-order variation. Future runs of this step use one thread.
* One thread is the same within a job but differs between the two machines: the
  result depends on the hardware. Future runs record the CPU and compare within
  one machine type only.
* Everything is identical within and between jobs: the step is repeatable on
  this runner type, and the earlier change came from something not repeated
  here (for example a different CPU count or template); stated as unexplained.
* "Repeatable" means identical parameter hashes; a spread under 0.01 mm in
  fiducial error is reported but not called identical.

## Which results use this step

Only the AFIDs test (and its diagnosis). BraTS-Reg pairs were already rigidly
aligned and went straight to the network. The lung, abdomen and liver studies
use elastix or the network, not this step. The older SimpleITK B-spline
baseline (`registration.py`) uses dense sampling, not this affine.
