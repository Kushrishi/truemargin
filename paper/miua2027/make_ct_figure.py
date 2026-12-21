"""Draw the CT-slice figure of the MIUA draft from the frozen figure case.

Usage::

    python paper/miua2027/make_ct_figure.py   # writes docs/figures/miua_ct_slice.{pdf,png}

Input: ``results/round_trip_pair/figure_case24.npz``, written by
``scripts/round_trip_pair_case.py figure`` (case chosen in advance in
``docs/round_trip_pair_protocol.md`` as the median-rho Lung-DIR-QA case). Panel (a)
shows nine-member disagreement on one coronal slice of the fixed CT; panel (b)
shows the landmarks within 4 mm of that slice, coloured by their real error under
the ensemble mean. Both panels mark the same landmarks, and squares mark blind
spots by the frozen rule (error in the case's top quarter, disagreement in its
bottom quarter; quartiles over all of the case's landmarks).
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "results" / "round_trip_pair" / "figure_case24.npz"
CASE = ROOT / "results" / "open_lung_elastix" / "cases" / "ldq_case24.json"
OUT = ROOT / "docs" / "figures" / "miua_ct_slice"


def main() -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    d = np.load(DATA)
    if not bool(d["reproduced"]):
        raise SystemExit("figure ensemble did not reproduce the recorded members")
    ct = d["fixed_slice"]  # (z, x) on the 2 mm grid
    dis = d["disagreement_slice"]
    sx, _, sz = (float(v) for v in d["spacing_xyz"])
    xz = d["landmark_xz_mm"]
    err = d["landmark_error_mm"]
    keep = np.isfinite(err)
    xz, err = xz[keep], err[keep]
    spread = d["landmark_spread_mm"][keep]

    # Blind spots by the frozen rule in truemargin.open_lung.case_metrics, with the
    # quartiles taken over every landmark of the case, not just those near the slice.
    case = json.loads(CASE.read_text(encoding="utf-8"))["readings"]["primary"]["values"]
    all_err = np.asarray([np.nan if v is None else v for v in case["error_mm"]], float)
    all_dis = np.asarray([np.nan if v is None else v for v in case["spread_mm"]], float)
    ok = np.isfinite(all_err) & np.isfinite(all_dis)
    blind = (err >= np.quantile(all_err[ok], 0.75)) & (spread <= np.quantile(all_dis[ok], 0.25))

    from scipy import ndimage

    # Stored values are HU + 1024 on this cohort's grid; window -1024 to 226 HU.
    # Lungs: the largest air region (below -424 HU) that does not touch the slice edge.
    labels, count = ndimage.label(ndimage.binary_opening(ct < 600, iterations=1))
    edge = set(np.unique(np.concatenate([labels[0], labels[-1], labels[:, 0], labels[:, -1]])))
    sizes = {i: int(np.sum(labels == i)) for i in range(1, count + 1) if i not in edge}
    lungs = labels == max(sizes, key=sizes.get)
    dis_max = float(np.ceil(np.percentile(dis[lungs], 99) * 2) / 2)
    err_max = 10.0
    extent = (0, ct.shape[1] * sx, 0, ct.shape[0] * sz)
    plt.rcParams.update({"font.family": "serif", "font.size": 8, "pdf.fonttype": 42})
    fig, axes = plt.subplots(1, 2, figsize=(5.2, 2.75), constrained_layout=True)
    for ax in axes:
        ax.imshow(ct, cmap="gray", vmin=0, vmax=1250, origin="lower", extent=extent)
        ax.set_xticks([])
        ax.set_yticks([])
        for side in ax.spines.values():
            side.set_visible(False)
    shown = np.ma.masked_where(~lungs, dis)
    im_a = axes[0].imshow(
        shown, cmap="Blues", vmin=0, vmax=dis_max, origin="lower", extent=extent, alpha=0.6
    )
    axes[0].scatter(xz[:, 0], xz[:, 1], s=6, facecolors="none", edgecolors="white", linewidths=0.5)
    for ax in axes:
        ax.scatter(
            xz[blind, 0],
            xz[blind, 1],
            s=70,
            marker="s",
            facecolors="none",
            edgecolors="white",
            linewidths=1.1,
        )
    axes[0].set_title("(a) Disagreement, inside the lungs", fontsize=8, loc="left", pad=6)
    order = np.argsort(err)
    im_b = axes[1].scatter(
        xz[order, 0],
        xz[order, 1],
        c=np.minimum(err[order], err_max),
        cmap="Oranges",
        vmin=0,
        vmax=err_max,
        s=14,
        edgecolors="#222222",
        linewidths=0.4,
    )
    axes[1].set_title(f"(b) Error at the same {len(err)} landmarks", fontsize=8, loc="left", pad=6)
    bar_a = fig.colorbar(im_a, ax=axes[0], shrink=0.75, pad=0.01)
    bar_a.set_label("disagreement (mm)")
    bar_b = fig.colorbar(im_b, ax=axes[1], shrink=0.75, pad=0.01, extend="max")
    bar_b.set_label("landmark error (mm)")
    axes[1].plot([6, 56], [8, 8], color="black", lw=1.5)
    axes[1].text(31, 11, "50 mm", color="black", ha="center", va="bottom", fontsize=6)
    vmax = err_max
    fig.savefig(OUT.with_suffix(".pdf"), bbox_inches="tight")
    fig.savefig(OUT.with_suffix(".png"), dpi=300, bbox_inches="tight")
    print(
        f"case rho {float(d['case_rho']):.3f}; {len(err)} landmarks near slice; "
        f"disagreement scale 0 to {dis_max} mm, error capped at {vmax:.0f} mm, "
        f"{int(np.sum(err > vmax))} above; blind spots near slice {int(blind.sum())}"
    )


if __name__ == "__main__":
    main()
