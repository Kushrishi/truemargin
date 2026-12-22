# Round trip on the published translation ensemble: AFIDs test

**Status: plan and power check fixed before any AFIDs image or fiducial file was
downloaded.** This file, `scripts/afids_power.py` and
`results/afids_round_trip/power.json` are committed first. The loader, runner,
comparison script and their tests are written next and merged before any
download; they may implement this file but not change it. Any later change to a
frozen choice is a deviation and is reported next to the result it affects.

## Why this study

On 140 BraTS-Reg brain MRI pairs ([result](bratsreg_equal_cost_result.md)), at
nine uniGradICON registrations per method, TrueMargin and the translation
ensemble of Tian, Hu and Iglesias (NeurIPS 2026; arXiv 2509.23355) showed no
difference (+0.057, 0.000 to 0.143). A pre-set secondary did clear zero: adding
TrueMargin's round-trip check (ICE) to their translation ensemble, with the
frozen combined ranker, ranked landmark error better than their ensemble alone
(+0.077, 0.019 to 0.153, 84 of 140). It had no multiplicity correction, so the
BraTS-Reg protocol made it a candidate default for network backbones, to be
tested on unread data before any claim. This is that test.

The network returns the reverse field from the same call, so adding the round
trip costs no extra registration.

"Combined beats disagreement" was not shown on COPDgene or Lung250M-4B (elastix,
lung) and is a stated limit there. This test asks the narrower question on a
network backbone and brain MRI; a pass here does not reopen the lung claim.

## Data (none downloaded yet)

AFIDs (Taha et al., Sci Data 2023, doi 10.1038/s41597-023-02330-9): 32
anatomical fiducials per brain, with a mean ("groundtruth") placement over
raters.

| Set | Subjects | Scans | Raters | Mean AFLE (paper) | Access |
| --- | ---: | --- | --- | --- | --- |
| LHSCPD (OpenNeuro ds004471, 1.0.1) | 40 | 1.5 T clinical T1w, Parkinson's disease | 5 | 1.57 mm | Images CC0; fiducials CC BY 4.0 (github.com/afids/afids-data) |
| SNSX (OpenNeuro ds004470, 1.0.1) | 32 | 7 T T1w, healthy | 3 | 0.96 mm | Images CC0; fiducials CC BY 4.0 |
| Template MNI152NLin2009cAsym, 1 mm | 1 | TemplateFlow T1w (full head) | 4 | 1.03 mm | TemplateFlow; fiducials CC BY 4.0 |

Never read by TrueMargin or by any earlier study here. uniGradICON's training
sets are COPDGene, OAI, HCP and Learn2Reg abdomen, so neither cohort is among
them (HCP is; AFIDs-HCP is not used). AFIDs-OASIS and AFIDs-HCP are not used
(data-use agreements).

## Task and frames

Each subject is registered to the template, as in the AFIDs registration
literature: **template fixed, subject moving**.

1. **Affine prealignment** (frozen, SimpleITK): moments-centred initial
   transform, 3-D affine, Mattes mutual information (50 bins), 10% random
   sampling (seed 20261222), shrink 4/2/1 with smoothing 2/1/0 voxels, regular
   step gradient descent (learning rate 1.0, 200 iterations per level, physical
   shift scales). The subject image is resampled onto the 1 mm template grid
   (linear). Nothing is tuned.
2. **Network:** `unigradicon==1.0.6`, checked weights, no instance optimisation,
   `preprocess(image, "mri")`, full-head images (no skull stripping, fixed now).
3. **Fiducials.** Template fiducials stay in template space. Subject fiducials
   are mapped into the template frame by the inverse of the prealignment
   affine. Coordinate system from each `.fcsv` header (`# CoordinateSystem`):
   RAS (or 0, or missing: Slicer's default) is turned into ITK's LPS by negating
   x and y; LPS (or 1) is used as is.
4. **Error** of a fiducial: distance between the template fiducial mapped by the
   ensemble mean forward field and the subject's mapped fiducial, in mm.
   **Identity error** (after prealignment only) is the same without the field.

Files are chosen by name only: per subject one `*T1w.nii.gz` in `anat/` (first
by name if several; reported) and one fiducial file whose name holds the
subject id and `groundtruth`; for the template, the file naming
`MNI152NLin2009cAsym` and `groundtruth`. A subject with no matching file, a
fiducial count other than 32, or a failed load is excluded and listed.

## Arms and scores

Same as the BraTS-Reg study, unchanged code (`bratsreg.SCORE_SOURCES`,
`combined_ranker` weight 0.4, `unigradicon_backbone.run_unigradicon_ensemble`):
`translation9` (members 0 to 8 of the published translation arm) and `offset9`
(TrueMargin's frozen offsets), nine calls each, forward and reverse from the
same calls. Scores `tian9`, `tian9_combined`, `tm9`, `tm9_spread` as defined
there. A subject counts only when all members of both arms pass.

## Outcomes

Per subject: Spearman rho of each score against its arm's error over the 32
fiducials. Paired median difference, frozen case bootstrap 95% interval
(10,000 replicates, seed 20261213), cases better, two-sided sign test.

* **Primary:** `tian9_combined` minus `tian9`, both cohorts pooled. Passes only if
  the interval is above zero.
* **Secondary**, descriptive, no multiplicity correction: the same in each
  cohort alone; `tm9` minus `tian9` (the BraTS-Reg H1, at more fiducials per
  case); `tm9_spread` minus `tian9`; case mean error of each arm and of the
  identity field. `tm9` against `tm9_spread` is descriptive only.

**Registration gate:** if the median subject mean error of `translation9` is not
below that of the identity field, the network has not registered these scans
usefully and every verdict is labelled descriptive.

### What each outcome leads to (fixed now)

* **Above zero:** the round trip on the translation ensemble becomes an option
  for network backbones in TrueMargin,
  documented with both test results and the cost (none extra). The claim is
  "adding the round trip to the published translation ensemble ranked error
  better on two brain MRI sets"; it is not a claim against Tian et al.'s method
  as published at 50 members.
* **Interval includes zero:** not shown on fresh data; the BraTS-Reg secondary
  stays a lead and the option is not added.
* **Below zero:** the BraTS-Reg secondary is reported as not repeating; the
  option is not added.

### Power (computed before any data, `scripts/afids_power.py`)

72 subjects, 32 fiducials each (published counts), base rho 0.31 (the BraTS-Reg
median for `tian9`), between-case SD of the true gain 0.05, 1,000 simulated
studies per row. Share of studies whose interval lies above zero, by the
correlation between the two scores (0.5 / 0.7 / 0.85):

| True median gain | 0.5 | 0.7 | 0.85 |
| ---: | ---: | ---: | ---: |
| 0 (false claim) | 0.04 | 0.03 | 0.02 |
| 0.020 | 0.12 | 0.16 | 0.21 |
| 0.035 | 0.26 | 0.37 | 0.56 |
| 0.050 | 0.46 | 0.63 | 0.83 |
| 0.077 (the BraTS-Reg estimate) | 0.84 | 0.93 | 1.00 |

Median interval width about 0.08. The two scores share the spread rank (weight
0.4), so a correlation near 0.7 is the most likely setting. The test settles the
question if the true gain is near the BraTS-Reg estimate, and is weak if it is
half that; a first estimate from one secondary is more likely too high than too
low. A "not shown" result is therefore weak evidence of no gain and will be
reported as such.

## Known limits, fixed now

* Inter-subject registration to a template, unlike the intra-patient BraTS-Reg
  pairs; uniGradICON without instance optimisation and without skull stripping.
* Fiducial placement error (mean AFLE about 1 to 1.6 mm) is not small next to
  registration error and lowers every rho.
* 7 T images (SNSX) may carry intensity inhomogeneity; no bias correction.
* Only coordinate-free per-subject summaries are published; fiducial files and
  images stay on the runner.

## Implementation (added 22 December 2026, before any AFIDs file was downloaded)

`src/truemargin/afids.py` (fiducial files, file choice, frozen affine),
`scripts/afids_study.py` (subject list by name; per-subject prealignment, then the
BraTS-Reg study's unchanged `run_case` with template fixed and subject moving),
`scripts/afids_compare.py` (the BraTS-Reg comparisons, read with S2 as primary,
pooled and per cohort), `scripts/afids_fetch.sh`, `tests/test_afids.py` and the
workflow `.github/workflows/afids-round-trip-study.yml` (GitHub runners). The
subject list is built from file names only (fiducial repository structure and
OpenNeuro object names); file contents are fetched only in the per-shard jobs,
and SHA-256 of every image, fiducial file and the template is logged there.
