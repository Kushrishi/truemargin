# Quick start

## Run the demo

```bash
truemargin demo
```

```text
TrueMargin demo: a synthetic 2-D warp with a known answer
  64 x 64 image, 8 registrations, 1.5 s
  true displacement (median)  2.265 px
  registration error (median) 0.491 px
  ensemble spread (median)    0.0533 px
  spread vs error, Spearman   0.303  (1 = spread ranks the error perfectly, 0 = no relation)
```

A smooth random image is warped by a known deformation, so the true error of the registration is known at every pixel. TrueMargin registers the pair eight times with small intensity changes and compares the spread of the eight results with that error.

Two things to read from it. The spread ranks the error only weakly here (Spearman 0.30). And the spread is about ten times smaller than the error, so it cannot be used as an error size without calibration. The [Python tutorial](python.md) walks through both.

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
5 of 5 checks passed
```

Each line recomputes a published number from the saved per-case records. `truemargin trust` checks every claim in the [trust report](https://github.com/Kushrishi/truemargin/blob/main/trust/README.md) against the file it cites.
