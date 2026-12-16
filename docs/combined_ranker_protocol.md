# Spread plus round-trip combined ranker: lung fit, COPDgene test

**Status: the ranker is frozen before any DIR-Lab COPDgene case was downloaded;
the loader is frozen before any packet member was opened.** This file, `src/truemargin/combined_ranker.py`,
`scripts/combined_ranker.py`, `tests/test_combined_ranker.py` and the fit record
`results/combined_ranker/fit.json` are merged before any COPDgene packet is
opened. Any later change to a frozen choice is a deviation and is reported next
to the result it affects.

## Why

On the DIR-Lab 4DCT expert landmarks ([result](dirlab_elastix_result.md)),
ensemble spread ranked landmark error (median within-case rho 0.57) no better
than the round-trip check, ICE (0.45; difference 0.003, -0.004 to 0.19). The two
signals come from different failures: members that disagree, and a forward map
the reverse map does not undo. This study asks whether a fixed mix of the two
ranks error better than ICE alone on expert landmarks it has never seen.

## The ranker (frozen)

Within one case, with `n` landmarks:

    score = w * rank(spread) / n + (1 - w) * rank(ICE) / n

Ranks make the score free of scale, so it moves between registrations and
organs unchanged. `w` was chosen on the **Lung-DIR-QA elastix records only**
(29 complete cases), as the value on a 0.05 grid with the highest median
within-case Spearman rho (ties to the smaller `w`): **w = 0.4**.

## What was looked at before freezing

`scripts/combined_ranker.py fit` writes every number below to
`results/combined_ranker/fit.json`.

* Lung-DIR-QA, the fitting set: median rho combined 0.72, ICE 0.67, spread 0.61.
  Leave one case out (weight refitted without the case): combined minus ICE
  +0.045 (0.032 to 0.060), better in 25 of 29. The grid is flat from 0.2 to 0.5,
  so the choice of `w` within that range matters little.
* Data already seen, **not evidence** (the same per-landmark values were used in
  earlier results): abdomen +0.038 (0.006 to 0.078), 19 of 27; liver +0.015
  (-0.013 to 0.104), 21 of 37; POPI -0.002 (5 cases).
* The DIR-Lab 4DCT per-landmark values stay on the private machine and were not
  used.

## Test data

DIR-Lab COPDgene (Castillo et al. 2013, Phys Med Biol 58:2861-2877,
doi 10.1088/0031-9155/58/9/2861): 10 patients with chronic obstructive pulmonary
disease, each with a breath-hold CT at full inhale and at full exhale and 300
expert landmark pairs (3,000 in all). Access is by the Emory request form;
images and landmark files stay off Git, off GitHub Actions and off public
storage, and only coordinate-free summaries are published, as for the 4DCT
cases.

**Packets and loader (added 2026-12-16, before any member was opened).** The
ten packets (`copd1.zip` to `copd10.zip`) were downloaded to the private machine
and hashed there; sizes and SHA-256 are in `src/truemargin/dirlab_copd.py`.
The loader (`dirlab_copd.py`) chooses members by name and uncompressed size
only: one `*eBH*.img` and one `*iBH*.img` whose byte count equals the published
512 x 512 x N int16 size, and one `*300*eBH*.txt` and one `*300*iBH*.txt`.
Images are read with the qualified DIR-Lab 4DCT convention (little-endian
int16, x fastest, no flip or rescaling); landmark rows map to millimetres by
xyz − 1, then the published spacing. A packet whose hash, member names or
image sizes do not match is **excluded and reported**, never read another way.
COPD2's page also lists a stray 256 x 256 x 112 size; only 512 x 512 x 102 is
accepted.

Run on the private machine, in order (`scripts/copd_study.py`):

    export TRUEMARGIN_COPD_ARCHIVES=~/DIRLab/COPDgene
    python scripts/copd_study.py check     # sizes, hashes, member names; nothing opened
    python scripts/copd_study.py run --work ~/copd_work --jobs 2
    python scripts/copd_study.py analyze --work ~/copd_work --terms terms.txt

`run` stamps the time it first opens a member. `analyze` writes
`results/combined_ranker/copdgene.json` and `copdgene_RUN.json`, with no
coordinates or image data.

## Registration and scoring

Unchanged from the DIR-Lab 4DCT study: exhale fixed, inhale moving (as T50
fixed, T00 moving), the same elastix Par0049 nine-member offset ensemble on the
2 mm grid, forward and reverse, the same per-landmark spread, ICE and error.

## Outcomes

`scripts/copd_study.py analyze` (which calls `combined_ranker.evaluate`)

* **Primary:** per-case Spearman rho of the combined score against error minus
  that of ICE; median over cases, frozen case bootstrap 95% interval (10,000
  replicates). The combined ranker is better only if the interval is above 0.
* **Secondary:** combined minus spread; median rho of each signal; sign test;
  mean registration error as context.

A result in either direction is reported, with the rank stated.

### Power, stated before the test

With 10 cases, resampling the per-case differences seen so far: if the gain is
like the lung fitting set (+0.045, SD 0.06), the interval excludes zero about 9
times in 10; if it is like the abdomen (+0.038, SD 0.12), about 2 times in 10;
like the liver, about 1 in 10. A "not established" result is therefore weak
evidence against the ranker, and will be reported as such.

## Known limits, fixed now

* The lung fit is in-sample for the weight; the leave-one-case-out check is the
  honest estimate on lung.
* Breath-hold inhale to exhale moves the lung much more than 4DCT phases. The
  registration settings were not tuned for it; its accuracy is reported as
  context, not changed.
* 10 cases from one centre.
