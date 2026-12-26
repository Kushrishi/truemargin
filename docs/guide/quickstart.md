# Quick start

## Run the demo

```bash
truemargin demo
```

```text
TrueMargin demo: a synthetic 2-D warp with a known answer
  64 x 64 image, 9 registrations, 1.2 s
  true displacement (median)  2.265 px
  registration error (median) 0.507 px
  ensemble spread (median)    0.0444 px
  spread vs error, Spearman   0.527  (1 = spread ranks the error perfectly, 0 = no relation)
  90% error radius            27.86 x spread, covers 94% of the held-out half
```

A smooth random image with a low-contrast patch in the middle is warped by a known deformation, so the true error of the registration is known at every pixel. TrueMargin registers the pair nine times, once for each of nine registration settings, and compares the spread of the nine results with that error.

Three things to read from it. The registration goes most wrong in the low-contrast patch, and the spread is highest there too, so the spread ranks the error moderately (Spearman 0.53). The raw spread is about ten times smaller than the error, so it is not an error size by itself. A conformal multiplier fitted on one half of the image turns it into a 90% radius, which covered 94% of the other half. [About the demo](demo.md) gives the design, which was fixed before the first run.

`truemargin demo --figure demo.png` also saves the error and spread maps side by side. `--json` prints the numbers for scripts. The demo shows how the pieces fit; it is not a study result.

## Check the saved results

From a clone of the repository:

```bash
truemargin check
```

```text
OK   phase-a-evidence   Phase A evidence: 30 anatomies, 33 manifest entries verified
OK   phase-b-evidence   Phase B evidence: 30 anatomies, 30 checkpoints verified
OK   ranking-metrics    MATCH: results/m6_exploratory/ranking_metrics.json reproduces from the saved records
OK   open-lung-report   open lung report: docs/open_lung_landmark_result.md matches results/open_lung/summary.json
OK   open-lung-tre      open lung TRE summary: results/open_lung_tre/summary.json matches the case records
OK   open-lung-learned  open lung learned table: docs/open_lung_learned_result.md matches results/open_lung_learned
OK   heldout-results    held-out results: liver step 2 (21 cases) and abdomen held-out (15 cases) reproduce from the saved case records
7 of 7 checks passed
```

Each line recomputes a published number from the saved per-case records. `truemargin trust` checks every claim in the [trust report](https://github.com/Kushrishi/truemargin/blob/main/trust/README.md) against the file it cites.
