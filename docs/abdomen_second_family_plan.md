# Abdomen: one more registration method, then stop

Drafted on 2026-12-22 and completed on 2026-12-23. It freezes when it is merged,
and nothing below runs on a patient image before that. The package was installed on
2026-12-23, after this plan and its runner were written, and has run only on the
synthetic images in step 1 of "Order of work".

## What already failed

Step 1 of `docs/abdomen_good_registration_protocol.md` tried eight elastix settings
on the 15 abdomen tuning cases. The best reached a median error of 7.12 mm. The
lung setting gave 9.45 mm, so the gain was 24.7%, under the 30% the plan asked for.
The outcome was "stop" (`docs/abdomen_good_step1_result.md`). That result stands and
is reported next to this one, whatever this one shows.

This is a second attempt with a different method on the same 15 cases, decided after
seeing the first one fail.

## Method and provenance

The three worst tuning cases (5, 13, 18) start 21 to 37 mm apart. Elastix moves
downhill from its starting point, so large shifts are a likely weak point.
ConvexAdam (Siebert, Hansen and Heinrich) first searches a wide range of shifts,
then refines the best one by gradient descent.

* Package `convexAdam` 0.2.0 from PyPI, Apache-2.0, wheel SHA-256
  `7744b4f85e0636e640b9d06f9b2dd8857500ad8a96c6657afc8e82df47ce7db8`, uploaded
  2025-03-04. The files used here are identical to repository commit `ed65c35d2ee4`
  (multimodallearning/convexAdam), checked on 2026-12-23.
* Installed alone (`--no-deps`, hash checked) in its own environment. It uses the
  torch, numpy, scipy, SimpleITK and nibabel builds step 1 used. The runner records
  every version and stops if the package version differs.
* Only the MIND version is used (`convex_adam_pt`). In the Learn2Reg overview
  (arXiv 2112.04489) ConvexAdam ranks first on Abdomen CT-CT, but that entry used
  features from a network trained on organ labels. This plan does not, so that
  ranking is not evidence for the version tested here.

Not chosen: uniGradICON, already run here without refinement (median 11.6 mm on
abdomen), and trained Learn2Reg entries.

## Could the method have seen these cases?

* The dataset paper (PMC11774459) lists the 30 pairs as 18 from Anti-PD-1 Melanoma,
  2 from Anti-PD-1 Lung (both on The Cancer Imaging Archive) and 10 from Barnes
  Jewish Hospital.
* The MIND version has no trained weights, so there is no training set to overlap
  with. What could carry over is its default values, which the authors chose while
  working on Learn2Reg.
* The Learn2Reg abdominal scans come from other collections: TCGA-KIRC, TCGA-KIRP and
  TCGA-LIHC, the BCV challenge and CHAOS. No collection is shared with this set. This
  compares collection names, not images.
* The organ masks come from TotalSegmentator, a trained network, as in step 1. Its
  training scans were not compared with these cases. The dataset authors also used
  it to prepare images before placing landmarks, so the masks are not independent of
  the dataset. The mask settings carry that caveat.

## Four settings

The package defaults (`mind_r` 1, `mind_d` 2, `grid_sp` 6, `lambda_weight` 1.25,
`selected_niter` 80, `selected_smooth` 0, `grid_sp_adam` 2, inverse consistency on)
on step 1's 2 mm grid and starting position, varying only:

* search half-width `disp_hw`: 4 (default, 48 mm) or 6 (72 mm);
* step 1's organ masks, on both images: off or on.

Images are extended to a multiple of six voxels by repeating the last plane, and the
field is cut back afterwards. Without this the package stretches its field slightly.

## Order of work

1. **Synthetic check, no patient image.** Random textures with known shifts of up to
   60 mm, different on each axis. Every setting must recover its shifts with a median
   error of at most 2 mm (one voxel). This catches swapped axes, signs and units. If
   it fails, the runner is corrected in a dated amendment before any patient image is
   used. **Passed on 2026-12-23** on the first run: 0.38 mm for all four settings on
   the small shift, and 1.78 mm for the two wide-search settings on the 60 mm shift,
   which is close to the limit (`results/abdomen_good/second_family_synthetic.json`).
2. **Merge.** The runner refuses to start unless its commit is on `main` and the
   synthetic check has passed.
3. **Register.** 15 cases x 4 settings, forward, no offset: 60 registrations. The four
   settings run again on cases 1 and 7. Fields are saved and no error is printed.
4. **Compare the repeats** before any landmark error is computed. Differences are
   reported and do not change the selection.
5. **Score and select once**, after all 68 registrations have ended.

A registration that raises an error, gives non-finite values or has a mask that is
too small counts as a failure. It is not tuned or retried. One that ends without a
record, from a crash or lack of memory, is run once more unchanged; if that also
ends without a record, it counts as a failure. No other graphics job runs alongside.

## Selection and pass rule, unchanged from step 1

* Score: per-case mean landmark error, then the median over the 15 cases.
* A setting that fails on more than 10% of cases is out.
* The lowest median wins. Ties within 0.1 mm go to the smaller search, then no mask.
* **Good:** at most 3.0 mm.
* **Better, not yet good:** at least 30% lower than the lung setting's 9.45 mm on the
  same cases, which is at most 6.62 mm.
* **Stop:** anything else.

The code calls the same function as step 1 (`abdomen_good.step1_outcome`).

## What happens next

* **Good or better:** the setting is frozen in code. A separate plan for the 15
  held-out cases, with an ensemble for this method, is written and merged before any
  of them is used.
* **Stop:** the abdomen investigation closes. No third method is tried on these cases,
  the held-out half is not registered for this question, and the limitation is
  reported: neither method aligned these abdomens well enough to test it. (The
  held-out landmarks were read in the earlier lung-setting tests, as the first
  protocol says, but in no part of this work.)

Either way the report gives all twelve settings from both methods. The chosen
setting's error is optimistic, because twelve settings were compared on the same 15
cases.

    python scripts/abdomen_second_family.py synthetic --root ROOT
    python scripts/abdomen_second_family.py run --root ROOT --step1-root STEP1
    python scripts/abdomen_second_family.py select --root ROOT --step1-root STEP1 \
        --out results/abdomen_good/second_family.json
