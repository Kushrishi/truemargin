# Protocol (v3, frozen on commit): does ensemble disagreement flag large misses of propagated bowel and stomach contours on CBCT?

Version 3 of 24 Dec 2026, revised after two independent checks. No image, contour or
registration of this dataset had been downloaded or seen when it was committed,
with the split file results/pancreas_contour/split.json and the power script
scripts/pancreas_contour_power.py. No download happens before the licence is
recorded (section 0).

## 0. Preconditions

- **Contours drawn by hand on each scan, not propagated.** Hong et al. 2022 (Sci
  Data, doi 10.1038/s41597-022-01758-9), Methods, says each patient's three image
  sets were segmented by hand by the same physician, then reviewed and edited by
  two physicists. The only registration transfer is between the de-identified and
  original copies of the same scan. **Met.**
- **Licence: not yet verified for Version 2.** The copy read was the collection
  page revision of Oct 2021, which names CC BY 4.0. The current DOI page
  (10.7937/TCIA.ESHQ-4D90) did not load from here on 24 Dec. **No download, not
  even of development data, until the current licence text and its date are
  recorded in this file by an amendment.** If it is not CC BY 4.0 or similarly
  open, stop.
- If either fails, stop and report. Nothing below runs.

## 1. Question and claim limit

Within a patient, do points on the **propagated** planning-CT contour that are far
from the manual CBCT contour have higher nine-member disagreement than points
that are close to it?

This tests what a user sees: the propagated contour on the day's CBCT. It covers
**large misses (nearest-surface distance > T)**. It does not cover the 2 to 3 mm
tolerance, dose, or a certified margin. Part of each distance is real change in
stomach and bowel contents with no true correspondence (section 8). So a pass
supports "disagreement flags where a propagated contour is far off". It never
supports "disagreement measures registration error here".

The whole dataset was selected for visible organ boundaries: "Selection was based
on image quality, specifically, on the visibility of OAR boundaries" (Hong et al.).
A result therefore applies to CBCTs of that quality, not to typical clinical
CBCTs.

## 2. Data and split (written rule, before any image is opened)

- Pancreatic-CT-CBCT-SEG, Version 2, TCIA DOI 10.7937/TCIA.ESHQ-4D90: 40
  patients, one breath-hold planning CT and two CBCTs each. For the primary, use
  the CBCTs resampled to the planning-CT grid, as released.
- **Development: 10 patients**, the IDs ending 003, 006, 012, 013, 015, 021, 025,
  030, 035, 036. These are the patients with two-observer CBCT contours. **Test:
  the other 30.** The rule depends only on the dataset paper. It is committed as
  a split file before download. Both CBCTs of a patient stay in that patient's
  group.
- The development and test groups were drawn from a set that was already
  selected for visible boundaries, so their image quality is not expected to
  differ by design. Report CBCT noise in a fat ROI and gas volume in the VOI for
  both groups. These summaries never choose settings.
- **Field of view.** 58 of the 80 CBCTs are limited-view (200-degree rotation,
  25 cm reconstruction); the rest are full-view (46.5 cm). Report the primary
  separately for limited-view and full-view CBCTs, with no pass rule. During
  registration, mask padding outside the CBCT reconstruction.
- Unit: the patient. Each patient has 2 CBCT pairs (fixed = CBCT, moving =
  planning CT, the adaptive direction).

## 3. Order of work and scored region

The scored region depends on T, so the order is fixed:
1. Compute T (section 5) in a **fixed T-region**, not the region below.
2. Freeze T with its hash.
3. Run the feasibility gate (section 4) on rigid alignment.
4. Choose the setting and run the accuracy and non-degeneracy gates, in the
   scored region below, using the frozen T.
5. Commit the chosen setting; only then register test patients.

The CBCT contours stop at the VOI (low-dose PTV + 1 cm). The CT contours run up to
2 cm further. Without care, the cut faces create false misses.

- **Manual CBCT surface:** remove faces that lie within 2 mm of the VOI boundary,
  and faces where stomach-duodenum and small bowel touch (within 2 mm of the
  other organ's manual contour).
- **Propagated points:** vertices of the warped planning-CT contour surface,
  resampled to a uniform 2 mm spacing. A point is scored only if it is:
  - at least T + 2 mm inside the VOI (1.5T + 2 mm in the 1.5T sensitivity),
  - inside the CBCT reconstruction,
  - more than T + 2 mm from the other organ's manual CBCT contour (1.5T + 2 mm in
    the sensitivity),
  - not from a face within 2 mm of the planning contour's own cut ends.
  The extra 2 mm stops a point from being called a miss only because the nearest
  manual face was trimmed away.
- Report the excluded area, per organ and per pair.

## 4. Registration and development gates (development patients only)

**Feasibility gate,** after T is frozen and before any registration choice, on
rigid alignment as released: at least 8 of the 10 development patients must have
a scored region of at least 5 cm2 in at least one organ. Otherwise stop: the VOI
leaves too little contour to test. (5 cm2 is a judgement: about 125 points at
2 mm spacing, enough for a stratum to hold 1 cm2 of each class.)

Do not assume the CT-to-CT settings transfer. Candidates, all nine-member
ensembles as in the paper:

1. elastix Par0011 + affine, offset-and-seed ensemble (the lung breath-hold
   setting);
2. the same, with the VOI expanded by 2 cm as fixed mask. In practice this mask
   needs a PTV, so a pass with it applies only to workflows that have one;
3. ConvexAdam, fixed now: package convexAdam 0.2.0 (wheel SHA-256
   7744b4f85e0636e640b9d06f9b2dd8857500ad8a96c6657afc8e82df47ce7db8, as in
   docs/abdomen_second_family_plan.md), MIND version (convex_adam_pt), package
   defaults, search half-width disp_hw 4 (48 mm), no organ masks, padding outside
   the CBCT reconstruction masked, nine offset-and-resampling members as in the
   abdomen test. If it is chosen, all test cases run on the desktop.

Development runs are forward only (CT to CBCT). The reverse direction is run only
for the chosen setting, afterwards.

**Choice, by contour overlap only, never by disagreement or misses.** Score = the
median over the 20 development pairs of the area-weighted mean nearest-surface
distance from propagated points to the manual CBCT surface, in the scored region
of section 3. The lowest score wins.

**Accuracy gate** (all must hold for the chosen setting):
- (a) it completes in at least 18 of 20 development pairs;
- (b) the median mean surface distance is at least 25% below rigid alignment
  alone (as released);
- (c) it is better than rigid in at least 15 of 20 pairs;
- (d) no pair is worse than rigid by more than 3 mm.

**Non-degeneracy gate,** checked after the choice and without using misses: all
nine members differ from each other, and disagreement at scored points has a
non-zero interquartile range in at least 90% of development organ-scan strata.

**Eligibility check,** after the setting is chosen: count the development
patients with at least one eligible stratum (section 6). This counts misses but
uses no disagreement values. If fewer than 7 of 10 have one, stop, since 20 of 30
test patients are needed.

If any gate fails: **stop**, report it as a feasibility result, and register
no test patient. There is no second choice. Elastix already failed the abdomen
CT-to-CT gate, so failure here is a real possibility.

## 5. Miss threshold T (development patients only, frozen before any test download)

T is an **operating threshold** for "a large miss", not a bound on contour
noise. The second observers had the planning CT and its contours as a guide
(Hong et al., technical validation), so the two-observer agreement may be
overstated.

Per organ: on the ten two-observer CBCTs in their original format and with their
own ROI, compute the symmetrised nearest-surface distance between the two
observers' contours in the **T-region**: points at least 5 mm inside the ROI
edge and more than 5 mm from the other organ's contour. Both observers' surfaces
are trimmed the same way as in section 3 (faces within 2 mm of the ROI edge or of
the other organ removed). Take each patient's 95th percentile,
then the equal-weight mean over the ten patients. T = max(mean, 5 mm). If the
original-format second-observer contours are not in the release, use the
resampled copies and record that in an amendment before T is computed.

T, with the SHA-256 of the file that holds it, is committed before any test
download.

Sensitivity: rerun the primary at 1.5T, with no pass rule.

## 6. Primary endpoint and one value per patient

- **Points:** propagated points (section 3), each carrying its 2 mm patch area.
  The propagated contour is the planning-CT contour warped by the ensemble-mean
  field.
- **Distance:** unsigned nearest distance from the point to the same organ's
  manual CBCT surface (trimmed as in section 3).
- **Miss:** distance > T for that organ.
- **Disagreement:** the ensemble spread sampled at the point.
- **Stratum AUROC:** within each organ-scan stratum (2 organs x 2 CBCTs),
  area-weighted AUROC of disagreement for misses against non-misses, with ties
  counted as one half. A stratum is eligible only if it has at least 1 cm2 of
  missed area and at least 1 cm2 of non-missed area.
- **Patient value:** unweighted mean of eligible strata AUROCs. Patients with no
  eligible stratum are listed, each with the reason (no misses, no non-misses,
  registration failure, no scored region). Eligibility never depends on
  disagreement.
- **Summary:** median of patient values, with a two-sided 97.5% percentile
  interval from 10,000 bootstrap resamples **of patients only** (seed fixed in the
  frozen file).

**Decision,** mutually exclusive and applied in this order:
1. Inconclusive if fewer than 20 test patients have a value, or if registration
   failed in more than 6 of 60 test pairs.
2. Pass if the lower bound is above 0.5 and the median is at least 0.6.
3. Fail if the upper bound is below 0.6.
4. Otherwise inconclusive.

0.6 is a judgement-based minimum for a useful flag, not a clinical threshold.

## 7. Added value (secondary, but fixes the word "useful")

Simple comparators, each fixed now with its direction (higher = more likely a
miss), scored with the same patient AUROC:
- displacement magnitude of the ensemble-mean field at the point;
- inverse distance to the VOI edge;
- inverse distance to gas (voxels below -500 HU on either scan);
- inverse CBCT gradient magnitude at the point.

For each, the paired per-patient difference (disagreement minus comparator), its
median and a two-sided 97.5% percentile patient interval.

**Wording rule.** "Useful" only if the primary is Pass **and** the interval is
entirely above 0 against every comparator. Otherwise, with a Pass, "ranks
misses; added value over simple cues not shown".

Image residual, ICE (ensemble-mean fields) and blur-only spread (ConvexAdam arm
only) are reported too, as descriptive.

## 8. Contents change and other secondaries (no pass rule)

Stomach and bowel volume and gas change between CT and CBCT, so some points have
no true correspondence.
- (a) Per CBCT pair, relative volume change of each organ inside the VOI. Report
  the primary separately for pairs below and above the development-set median,
  and for strata with volume change under 10%.
- (b) Rerun the primary excluding points within 10 mm of gas on either scan.
- (c) Signed distance (inside or outside the manual contour) for misses.
- (d) Reverse direction: points on the trimmed manual CBCT surface, distance to
  the propagated contour.

If (a) or (b) moves the median AUROC by more than 0.05, the paper must say that
the result depends substantially on content change.

## 9. Power (simulated on made-up data)

Script: scripts/pancreas_contour_power.py (seed
20261224, 1,000 simulations, 2,000 bootstrap resamples). The per-patient AUROC is
drawn from Normal(mu, sd), clipped to [0, 1]. The rule is as in section 6. Power
is **conditional on every patient having a value**, and only the Pass column is
power. Fail and inconclusive are shown so the outcomes can be read in full.

| n | sd | mu 0.50 | 0.55 | 0.60 | 0.65 | 0.70 |
|---|---|---|---|---|---|---|
| 30 | 0.08 | F 1.00 | F .70, I .30 | P .50, I .49 | P 1.00 | P 1.00 |
| 30 | 0.12 | F .91, I .09 | F .35, I .62 | P .51, I .48 | P .97 | P 1.00 |
| 30 | 0.16 | F .68, I .32 | P .06, F .22, I .72 | P .46, I .53 | P .91 | P 1.00 |
| 20 | 0.08 | F .98 | F .55, I .45 | P .49, I .49 | P .99 | P 1.00 |
| 20 | 0.12 | F .77, I .23 | P .05, F .26, I .69 | P .45, I .53 | P .93 | P 1.00 |
| 20 | 0.16 | F .55, I .45 | P .07, F .18, I .75 | P .36, I .62 | P .80 | P .97 |

At a true median of 0.55 the result is mostly a fail when sd is 0.08, and mostly
inconclusive when sd is 0.12 or more.

Comparator rule at n = 30 (paired difference drawn from Normal(delta, sd); power =
chance that the interval is above 0 against one comparator):

| sd | delta 0.03 | 0.05 | 0.08 |
|---|---|---|---|
| 0.08 | .28 | .69 | .98 |
| 0.12 | .13 | .35 | .73 |

"Useful" needs this against all four comparators, so its power is lower again.
The between-patient sd is unknown; estimate it on development patients and
report it, without changing any rule.

## 10. Evidence label and positioning

Fresh data: no image, contour or result of this dataset has been seen. The test
is pre-specified, on new data, on 30 patients, from one centre. Each patient has
one observer, and the contours were reviewed by two physicists. Development
choices (setting, gates, T) use the 10 development patients only.

Prior work: Smolders et al. 2023 (Phys Med Biol 68, 245027) checked the
voxel-level confidence calibration of learned DIR uncertainty against manual
contours on repeat CT of head-and-neck and lung patients, not CBCT. This test
differs in its setting (public CT-to-CBCT, bowel organs), its target (large
contour misses) and its method (a training-free ensemble against simple cues).
No novelty is claimed before a literature search.

## 11. Compute and scheduling

The 176 s median per elastix registration used four threads. Development: 3
candidates x 20 pairs x 9 members, forward only. Test: 60 pairs x 9 members x 2
directions = 1,080 registrations, about 54 runner-hours on Actions. The 98-case
Ruggieri rerun has priority: agree runner time with "Find top comparables and
ways to beat them" and do not start while it runs, unless the desktop is free.
The NBIA download route from Actions is untested; try it on one development
patient first, after the licence is recorded.
