# Equal-cost test against Tian et al. on BraTS-Reg expert landmarks

**Status: frozen before any BraTS-Reg file was downloaded.** This file and
`scripts/bratsreg_power.py` (with its output
`results/bratsreg_equal_cost/power.json`) are committed before any BraTS-Reg
archive is fetched. The runner, loader and their tests are written next and
merged before the archive is fetched; they may implement this file but not
change it. Any later change to a frozen choice is a deviation and is reported
next to the result it affects.

## Why this study

Against the transformation-equivariance method of Tian, Hu and Iglesias
(NeurIPS 2026; arXiv 2509.23355), TrueMargin ranks second of three as shipped:
on the 30 Lung-DIR-QA cases their 50-member translation arm ranked
uniGradICON's landmark error better than our 9-member offset ensemble
([result](open_lung_equivariance_result.md)); at 50 members against 50 on 70
abdomen and liver cases no difference was shown
([result](size_matched_equivariance_result.md)). Both tests only varied the
member count.

The case a user meets is a fixed budget. This study gives both methods the same
budget, **nine network calls per case**, and lets each use what it actually
offers:

* Tian et al.: nine translated copies of the moving image, forward fields only,
  spread as the uncertainty (as published).
* TrueMargin: nine offset copies, and the **combined ranker** (spread plus the
  round-trip check, ICE; `docs/combined_ranker_protocol.md`, weight 0.4,
  unchanged). uniGradICON returns the forward and the reverse field from the same
  call (`unigradicon_backbone.register_member`), so ICE costs no extra call.

## Data search (done before freezing)

TrueMargin's earlier tests used POPI, Lung-DIR-QA, DIR-Lab 4DCT, DIR-Lab
COPDgene, Abdominal-DIR-QA and Liver-DIR-QA; Lung250M-4B is the pending fresh
test. Searched again on 19 December 2026 for openly downloadable registration
sets with expert landmarks that TrueMargin has never read (live Zenodo and
OpenNeuro records checked that day):

| Set | Landmarks | Access, licence, size | Decision |
| --- | --- | --- | --- |
| **BraTS-Reg training** (Baheti et al., arXiv 2112.06979; Zenodo 10.5281/zenodo.14642405, v1, 14 Jan 2025) | 140 pre-operative / follow-up brain MRI pairs of glioma patients, 6 to 50 expert landmarks per pair, placed on the pre-operative scan and matched on the follow-up | Open on Zenodo; CC BY-ND 4.0; challenge terms: cite, do not redistribute; `BraTSReg_Training_Data.zip` 3,722,386,869 bytes, md5 `3a3026d6b8de4699b22e6edf0472bdd2` | **Chosen.** Intra-patient, expert landmarks, largest unread set, a new organ for TrueMargin. Tian et al. used BraTS-Reg only for a qualitative case study, with no landmark scoring |
| AFIDs: LHSCPD (OpenNeuro ds004471, 40 subjects, 325 MB) and SNSX (ds004470, 32 subjects, 1.07 GB) | 32 anatomical fiducials per brain, placed by trained raters (Taha et al., Sci Data 2023) | Images CC0 (OpenNeuro, snapshot 1.0.1); fiducials CC BY 4.0 (github.com/afids/afids-data) | **Kept in reserve, not read.** Subject-to-template correspondence, not intra-patient; the next fresh set if this study leads to a frozen change |
| AFIDs-OASIS, AFIDs-HCP | as above | Images under OASIS / HCP data-use agreements | Not used: needs an account and agreement |
| BraTS-Reg validation | none released | Zenodo, 533 MB | No landmarks |
| LUMIR test landmarks, ReMIND2Reg, Learn2Reg ThoraxCBCT test | held by organisers | — | Not open |

No unread open lung or abdomen landmark set was found beyond those listed in
the reopen plan.

## What was looked at before freezing

* The lung, abdomen and liver results named above, and the combined ranker's
  lung fit and COPDgene result. None is BraTS-Reg data.
* Public descriptions of BraTS-Reg (challenge paper, Zenodo record, challenge
  site). No BraTS-Reg image or landmark file has been downloaded or opened, and
  uniGradICON has never been run on it. uniGradICON's published training sets
  are COPDGene, OAI, HCP and Learn2Reg abdomen; BraTS-Reg is not among its
  training or evaluation sets.

## Data and frames

* **Cases:** all 140 training pairs, in identifier order. None is chosen or
  dropped by result. A pair whose files fail to load is excluded and listed.
* **Images:** the contrast-enhanced T1 (`t1ce`) of each scan, as distributed
  (skull-stripped, rigidly aligned to SRI24, 1 mm). Chosen now and not tuned.
* **Direction:** follow-up scan fixed, pre-operative scan moving, as in the
  challenge (follow-up landmarks are mapped to the pre-operative scan). The
  forward field is defined on the follow-up grid.
* **Landmark readings.** The challenge's evaluation code is not public, so the
  coordinate convention is fixed by a check that uses images only. Readings
  tried: (a) zero-based voxel indices, (b) one-based voxel indices, (c) the
  values as physical millimetres in the image frame. A reading is admissible if
  at least 95% of landmarks, in both scans, fall on non-zero (brain) voxels.
  The primary reading is the first admissible one in the order (a), (b), (c);
  the others that are admissible are sensitivity readings. If none is
  admissible the study stops before any registration and reports why.
* **Error** of a landmark: distance between the follow-up landmark mapped by the
  ensemble mean forward field and its pre-operative partner, in mm. Fields are
  read at landmark positions by trilinear interpolation.
* Images and landmark files stay on the machine that runs the study (a GitHub
  runner or Kush's Mac) and are deleted after it. Only coordinate-free
  per-case summaries are published (CC BY-ND: no derived data are shared).

## Registration and arms

`unigradicon==1.0.6`, checked weights (`unigradicon_backbone.WEIGHTS_SHA256`),
no instance optimisation, the package's MRI preprocessing
(`unigradicon.preprocess(image, "mri")`: image minimum to 99th percentile),
`register_pair` as in the earlier studies, native 1 mm grid. Member rule,
blockwise mean and spread (`sigma = sqrt(tr S / 3)`, `1/N`) and ICE (forward
mean composed with reverse mean, as in `docs/open_lung_learned_protocol.md`)
are unchanged.

* **`offset9`**: the nine frozen offsets `elastix_backbone.OFFSETS_MM`
  (U(-2, 2) mm per axis), forward and reverse from the same nine calls.
* **`translation9`**: members 0 to 8 of the published translation arm
  (`equivariance.perturbation("translation", k)`, U(-1%, +1%) of the grid per
  axis, about 2.4 mm on a 240-voxel axis at 1 mm). A translation by `t` is the offset `-t`, so
  the reverse field comes from the same call by the same formula.

A case counts only when all nine members of both arms pass. 18 network calls
per case, 2,520 in all.

Scores per landmark:

| Score | Calls | Description |
| --- | ---: | --- |
| `tian9` | 9 | `translation9` spread (Tian et al. as published, at nine members) |
| `tm9` | 9 | combined ranker on `offset9` spread and `offset9` ICE (TrueMargin) |
| `tm9_spread` | 9 | `offset9` spread alone |
| `tian9_combined` | 9 | combined ranker on `translation9` spread and `translation9` ICE |

Each score is ranked against its own arm's error (`tm9`, `tm9_spread` against
`offset9` error; `tian9`, `tian9_combined` against `translation9` error), as in
the earlier head-to-heads.

## Outcomes

Per case: Spearman rho of each score against error (`open_lung.case_metrics`).
Paired comparison: median over cases of the per-case difference, frozen case
bootstrap 95% interval (`open_lung.bootstrap_median_interval`, 10,000
replicates, seed 20261213), count of cases better, two-sided sign test.

* **Primary (H1):** `tm9` minus `tian9`, primary reading. Claimed only if the
  interval excludes zero and every admissible sensitivity reading gives the same
  verdict.
* **Secondary**, descriptive, no multiplicity correction:
  * S1 `tm9_spread` minus `tian9`: offset against translation at nine members.
  * S2 `tian9_combined` minus `tian9`: does the round trip add to their shifts?
  * S3 `tm9` minus `tian9_combined`: offsets against translations inside the
    combined ranker.
  * S4 accuracy: case mean error of each arm and of the identity field (the
    images are already rigidly aligned).
  * S5 `tm9` minus `tm9_spread`: does the round trip add to the offset spread?
    Both are ranked against `offset9` error. (Amendment 1, below.)

### Registration gate (fixed now)

If the median over cases of `offset9` case mean error is not below that of the
identity field, uniGradICON has not registered these scans usefully. Every
verdict is then labelled descriptive, and the result says "registration not
usable" next to it.

### What each outcome leads to (fixed now)

* **H1 above zero: TrueMargin first at equal cost.** The method page, MIUA
  draft and trust report say so, with the budget (nine calls each) and the
  organ stated. Rank against Tian et al.: first of two at equal cost on brain
  MRI; the lung 50-member result is still reported.
* **H1 below zero: Tian et al. first.** If S2 is above zero, the translation
  scheme with the round trip becomes a candidate default for network
  backbones: frozen as its own change and tested on the AFIDs reserve before
  any claim. If not, TrueMargin cites them as better at ranking and rests its
  case on the calibrated millimetre radius and expert-landmark evidence, which
  their paper does not report.
* **Interval includes zero: no difference shown** at equal cost on 140 pairs,
  stated with the power below. Do not write "tied". S2 is read as in the
  previous branch.
* BraTS-Reg is spent for confirmatory use after this study either way.

### Power (computed before any data, `scripts/bratsreg_power.py`)

Simulated with 140 cases, base within-case rho 0.50, between-case SD of the
true gain 0.05, landmark counts uniform 6 to 50 (the published range) or fixed
at 10 or 25, and correlation between the two scores 0.5, 0.7 or 0.85; 1,000
simulated studies each. Full table: `results/bratsreg_equal_cost/power.json`.

Share of simulated studies whose interval lies above zero (score correlation
0.7, the middle setting; the range over 0.5 to 0.85 in brackets):

| True median gain | Landmarks 6 to 50 | Fixed 10 | Fixed 25 |
| ---: | ---: | ---: | ---: |
| 0 (false claim) | 0.03 (0.02 to 0.03) | 0.02 (0.01 to 0.02) | 0.03 (0.03 to 0.04) |
| 0.020 | 0.24 (0.19 to 0.33) | 0.09 (0.08 to 0.11) | 0.24 (0.19 to 0.39) |
| 0.035 | 0.54 (0.43 to 0.76) | 0.19 (0.16 to 0.29) | 0.61 (0.40 to 0.77) |
| 0.045 | 0.76 (0.61 to 0.93) | 0.28 (0.21 to 0.42) | 0.79 (0.63 to 0.95) |
| 0.060 | 0.96 (0.85 to 1.00) | 0.50 (0.39 to 0.70) | 0.97 (0.86 to 1.00) |
| 0.080 | 0.99 (0.98 to 1.00) | 0.76 (0.57 to 0.94) | 1.00 (0.98 to 1.00) |

Median interval width: about 0.06 with 6 to 50 landmarks, 0.10 with 10.
So with the published landmark range the test detects a gain of about 0.05 or
more most of the time (power about 0.76 at 0.045 and 0.96 at 0.06), and is weak below
0.035. If the landmark files turn out to hold about 10 landmarks per pair,
power falls to about 0.3 at 0.045; the landmark count per pair is reported
with the result so the reader can place it in this table.

Gains seen so far for comparison: combined minus ICE +0.045 (lung fit, leave
one case out) and +0.088 (COPDgene); translation50 minus offset9 +0.035 (lung).
A smaller true gain will most likely come out as "no difference shown"; that is
weak evidence of no gain and will be reported as such.

## Known limits, fixed now

* uniGradICON without instance optimisation; its accuracy on post-operative
  brain MRI is unknown and is reported as context (S4).
* Landmarks near the resection may have no true partner. All landmarks are used
  because the files do not mark them; this is the setting where an uncertainty
  signal should matter most.
* The combined weight (0.4) was fitted on elastix lung records, not on
  uniGradICON or brain. It is used unchanged; S1 shows what spread alone does.
* The `translation9` members are the first nine of the published 50-member
  stream. Tian et al. published 50 members; nine is their method at our budget.
* Radius width at matched coverage (the Ruggieri question in the reopen plan) is
  not part of this study.

## Run (after the runner is merged)

Fetch `BraTSReg_Training_Data.zip` from Zenodo on the runner, check size and
md5, record SHA-256, run all 140 cases, then compare. The runner, loader and
comparison script are written to this file and merged before the fetch.

## Implementation notes (added 19 December 2026, before any BraTS-Reg file was downloaded)

Code: `src/truemargin/bratsreg.py`, `scripts/bratsreg_study.py`,
`scripts/bratsreg_compare.py`, `tests/test_bratsreg.py` and the workflow
`.github/workflows/bratsreg-equal-cost-study.yml`. They fill in details the
text above leaves open; none changes a choice above.

* **Files** are chosen by member name only: `_00_` is the pre-operative scan,
  `_01_` the follow-up; one `*_t1ce.nii.gz` and one `*landmark*.csv` per scan.
  A case with a missing or doubled file is excluded and listed.
* **Landmark files:** columns named x, y, z when there is a header, else the
  last three numeric columns. Rows are paired by landmark id when both files
  carry the same ids, else by row order; unequal counts exclude the case.
* **Reading check** is pooled over all cases (summed landmark counts), per
  scan; it runs in its own job before any registration and stops the study if
  no reading is admissible. It writes counts only.
* **Uncomputable landmarks:** a landmark whose mapped point leaves the grid
  gets no error, spread or ICE and is dropped from that score; counts used are
  recorded per score. A score needs at least four landmarks in a case.
* **What leaves the runner:** per case and reading, the rho of each of the four
  scores, the case mean error of each arm and of the identity field, landmark
  counts, member failure reasons and timings, and SHA-256 of the files read.
  No coordinates, per-landmark values or image data.
* `unigradicon_backbone.run_unigradicon_ensemble` gained `offsets_mm` and
  `modality` arguments; their defaults keep every earlier study's call
  unchanged.

## Amendment 1 (19 December 2026, before any BraTS-Reg file was downloaded)

Prompted by the Lung250M-4B fresh test (truemargin branch `lung250-result`,
`docs/lung250_result.md`), where the combined score did not beat disagreement
alone (-0.008, -0.020 to 0.033, 6 of 15), after COPDgene showed the same
(-0.002). Added before the archive was fetched; no outcome of this study
was known.

* **S5** `tm9` minus `tm9_spread` is added as a secondary (code:
  `scripts/bratsreg_compare.py`). It is the third test of "combined beats
  disagreement", at no extra network calls.
* **Reading H1 with S5 and S1.** H1 still decides the rank against Tian et al.
  If H1 is above zero but S5 is not, the claim is "TrueMargin's nine-member
  offset ensemble ranks first at equal cost"; it is not evidence that the
  round trip helps, and the combined ranker is not made the default. If S1
  (spread alone) is above zero and H1 is not, both are reported and the rank
  is stated from H1, with S1 next to it as descriptive.
