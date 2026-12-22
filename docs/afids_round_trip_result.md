# Round trip on the translation ensemble, AFIDs brain MRI: result

**Not settled: the registration check failed.** Protocol:
[afids_round_trip_protocol.md](afids_round_trip_protocol.md), fixed (with its
runner and power check) before any image or fiducial was downloaded. Run
[50976768147](https://github.com/Kushrishi/truemargin/actions/runs/50976768147),
attempt 1, from main at `c7fce43`. Every number below is read from
`results/afids_round_trip/compare.json`; per-subject summaries are in
`results/afids_round_trip/records/`.

## Data and run

* 72 of 72 subjects listed and completed in all arms (LHSCPD 40, SNSX 32); none
  excluded, no member failed.
* 32 fiducials per subject, read in physical millimetres after the frozen
  affine prealignment to MNI152NLin2009cAsym.

## Registration gate (fixed in the protocol)

The gate asks whether `translation9` lowers the median subject mean error below
the identity field. It does not: pooled median 18.0 mm for `translation9` and
18.1 mm for `offset9`, against 5.1 mm for the identity field. So, by the frozen
rule, every verdict below is descriptive.

The failure sits in one cohort:

| Cohort (median subject mean error) | Identity | `offset9` | `translation9` | Network better than identity |
| --- | ---: | ---: | ---: | ---: |
| LHSCPD (1.5 T) | 7.0 mm | 25.9 mm | 25.8 mm | 4 of 40 |
| SNSX (7 T) | 4.3 mm | 3.3 mm | 3.3 mm | 22 of 32 |

On LHSCPD, uniGradICON moved the fiducials about 20 mm away from where the
affine had put them in most subjects. Likely cause (not tested): the LHSCPD
scans are gadolinium-enhanced (dataset README), and contrast-enhanced vessels
and dura change the image the network sees after its fixed 99th-percentile
intensity scaling. The protocol had no step for contrast; this was not checked
before the run.

Correction (22 Dec): the accuracy verdict labels in `compare.json` were
reversed (a lower error was read as worse). They were relabelled from the
stored records with no registration rerun; no number, ranking verdict or
statement in this document changed.

## Ranking (median within-subject Spearman rho, nine network calls per method; descriptive)

| Comparison | Median difference | 95% interval | Second better | Verdict (descriptive) |
| --- | ---: | --- | ---: | --- |
| **S2 (primary)** `tian9` with the round trip minus `tian9` | +0.010 | −0.052 to 0.092 | 38 of 72 | no difference shown |
| H1 `tm9` minus `tian9` | +0.007 | −0.058 to 0.099 | 36 of 72 | no difference shown |
| S1 offset spread alone minus `tian9` | +0.008 | −0.037 to 0.043 | 38 of 72 | no difference shown |
| S3 `tm9` minus `tian9` with the round trip | +0.009 | −0.008 to 0.027 | 39 of 72 | no difference shown |

By cohort (fixed as reported, not tested): on SNSX, where the network did
register, S2 was +0.070 (0.001 to 0.171), 21 of 32, and H1 +0.088 (−0.003 to
0.152); on LHSCPD, where it did not, S2 was −0.069 (−0.250 to 0.046) and median
rho for `tian9` was 0.07.

## How this is read

* The question is **not settled**. The fixed rule makes all verdicts
  descriptive when the network fails to register, and it failed on 36 of the
  40 LHSCPD subjects. Ranking the error of a failed registration is a different
  question from the one the test asked.
* The round trip on the translation ensemble is **not added** as an option for
  network backbones. The BraTS-Reg secondary (+0.077) stays a lead.
* The SNSX numbers point the same way as BraTS-Reg, but they are one cohort
  picked after seeing the gate, so they are not evidence for the option.
* AFIDs LHSCPD and SNSX are now spent for confirmatory use.

## Next step

1. Cause, on the spent LHSCPD scans only: check whether the network's error
   comes from the contrast (for example, compare its output with and without
   clipping the enhanced voxels). Nothing tuned there is tested there.
   Script: `scripts/afids_lhscpd_diagnosis.py`, workflow
   `afids-lhscpd-diagnosis.yml` (exploratory; also checks the scans' shorter
   head-to-foot coverage as a second possible cause).
2. Fresh test: no further open brain set with expert landmarks is known. AFIDs
   on OASIS-1 needs a data-use agreement, so the option waits for that or for
   another unseen landmark set.

## Exploratory check of the LHSCPD failure (after the test, spent data)

One unshifted network call per variant on 8 LHSCPD subjects that the affine
had left under 8 mm, and 4 SNSX controls, picked by name before any variant ran
(run [51002338620](https://github.com/Kushrishi/truemargin/actions/runs/51002338620),
`results/afids_round_trip/diagnosis/`). Median subject mean error:

| Cohort | Affine only | As in the test | Intensity capped | Template cut to scan coverage | Both |
| --- | ---: | ---: | ---: | ---: | ---: |
| LHSCPD (8) | 4.3 mm | 24.4 mm | 6.5 mm | 22.0 mm | 5.8 mm |
| SNSX (4) | 5.2 mm | 3.1 mm | 2.4 mm | 3.1 mm | 2.4 mm |

"Intensity capped" limits the subject's intensities to the 90th percentile of its
non-zero voxels before the network's own scaling. Capping removes most of the
failure, while matching the coverage does almost nothing. The likely cause is
therefore intensity scaling: the bright gadolinium-enhanced voxels set the top
of the network's 99th-percentile range and compress the brain's contrast. Even
when capped, the network did not beat the affine on LHSCPD (6.5 mm against 4.3 mm).

This is exploratory and on spent data. No cap is adopted from it. A future MRI
test would fix an intensity step on development data before it reads fresh
data. One caveat: the affine-only error of three SNSX controls differed from the
test run by 1 to 2 mm (for example, sub-C006 was 3.7 mm in the test and 5.1 mm
here), so the frozen SimpleITK affine is not exactly repeatable between runs.

## Limits

One network (uniGradICON 1.0.6, no instance optimisation). Subject-to-template
registration with a frozen affine, no skull stripping. Fiducials are expert
placements, but on LHSCPD the affine already left several subjects 20 to 45 mm
off. Ranking is not accuracy.
