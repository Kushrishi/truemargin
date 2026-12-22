# Equal-cost test against Tian et al. on BraTS-Reg: result

**No difference shown at equal cost.** Protocol:
[bratsreg_equal_cost_protocol.md](bratsreg_equal_cost_protocol.md), fixed (with
its runner and power check) before the archive was downloaded. Run
[50940588215](https://github.com/Kushrishi/truemargin/actions/runs/50940588215),
attempt 1, from main at `6b1dd4b`. Every number below is read from
`results/bratsreg_equal_cost/compare.json`; the per-case summaries are in
`results/bratsreg_equal_cost/records/` (no coordinates, per-landmark values or
image data, as the dataset terms require).

## Data and run

* Archive size and md5 matched the Zenodo record; SHA-256 in
  `results/bratsreg_equal_cost/archive.sha256`.
* 140 of 140 training pairs loaded and completed in both arms; no member failed.
* Landmark reading: only the physical-millimetre reading was admissible (all
  1,252 landmarks on brain voxels in both scans; 0 under either voxel reading),
  so it is the primary and only reading (`qualify.json`).
* Landmarks per pair: 6 to 20, median 8. The protocol planned for the published
  range of 6 to 50; at about 10 per pair its power table gives about 0.28 at a
  true gain of 0.045 and about 0.50 at 0.06.

## Registration gate

uniGradICON registered the scans usefully: median case mean error 2.62 mm for
`offset9` and 2.63 mm for `translation9`, against 3.90 mm for the identity field
(the scans are already rigidly aligned). Verdicts are not descriptive-only.

## Ranking (median within-case Spearman rho, nine network calls per method)

| Comparison | Median difference | 95% interval | Second better | Verdict |
| --- | ---: | --- | ---: | --- |
| **H1** TrueMargin (`tm9`) minus Tian et al. (`tian9`) | +0.057 | 0.000 to 0.143 | 80 of 140 | no difference shown |
| S1 offset spread alone minus `tian9` | 0.000 | −0.042 to 0.057 | 69 of 140 | no difference shown |
| S2 `tian9` with the round trip minus `tian9` | +0.077 | 0.019 to 0.153 | 84 of 140 | second better (secondary) |
| S3 `tm9` minus `tian9` with the round trip | 0.000 | −0.011 to 0.012 | 63 of 140 | no difference shown |

Median rho: `tian9` 0.31, `tm9` and `tian9_combined` 0.43, `tm9_spread` 0.37.
The H1 interval's lower end is exactly zero (per-case rho differences on 6 to 20
landmarks take few distinct values), so by the frozen rule nothing is claimed.

Accuracy (S4): the two arms did not differ in case mean error.

Correction (22 Dec): the accuracy verdict labels in `compare.json` were
reversed (a lower error was read as worse). They were relabelled from the
stored records with no registration rerun; no number, ranking verdict or
statement in this document changed.

## How this is read (as fixed in the protocol)

* **Rank against Tian et al.: no difference shown at equal cost** on expert
  brain landmarks. Not "tied": the interval runs from 0 to a gain of 0.143 for
  TrueMargin. The test was weak, because of the landmark
  count. The earlier lung result (their 50 members against TrueMargin's 9) is
  unchanged.
* **S2 is above zero.** Under the protocol, the published translation scheme
  with the round-trip check becomes a candidate default for network backbones.
  It is a secondary without multiplicity correction, so it is a lead, not a
  claim. It is frozen as its own change and tested on the unread AFIDs brain
  sets before anything is claimed.
  Later: the AFIDs test did not settle it, because the network failed to
  register one of its two cohorts ([result](afids_round_trip_result.md)).
* S1 and S3 show the two shift schemes ranked alike, with or without the round
  trip. This suggests that what H1 and S2 carry comes from adding the round
  trip, not from the shifts.
* "Combined beats disagreement" is a stated limit after COPDgene and
  Lung250M-4B; the BraTS-Reg comparison of `tm9` with `tm9_spread` (rho 0.43
  against 0.37) is descriptive only.

## Limits

One network (uniGradICON 1.0.6, no instance optimisation), one sequence (t1ce),
one disease (diffuse glioma, pre-operative against follow-up). Landmarks near
the resection may have no true partner. Ranking is not accuracy, and landmark
error is not a clinical outcome. BraTS-Reg is now spent for confirmatory use.
