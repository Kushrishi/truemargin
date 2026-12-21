"""Draw Fig. 3 of the MIUA draft from the committed result summaries.

Usage::

    python paper/miua2027/make_figures.py          # write docs/figures/miua_case_panels.{png,pdf}
    python paper/miua2027/make_figures.py --check  # recompute medians only, write nothing

Panel (a): per case, Spearman rho of ensemble disagreement minus rho of the round
trip (ICE), for every cohort that has both, with the median of paired differences
that the summary file reports. The script stops if its own median differs from
the reported one, so the figure cannot drift from the numbers in the text.

Panel (b), post hoc: per case, disagreement rho against the case's mean landmark
error. It asks whether disagreement ranks error only when the alignment has
failed. No test is attached to it.
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "figures" / "miua_case_panels"

CLASSICAL = "#257de0"  # elastix
DEEP = "#f47230"  # uniGradICON


def _load(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _from_summary(block: dict) -> list[tuple[str, float, float, float]]:
    """(case, spread rho, ICE rho, mean error) for complete cases."""
    rows = []
    for case, rec in sorted(block["cases"].items()):
        sig = rec.get("signals")
        if sig is None:
            continue
        if sig["spread"].get("status") != "complete" or sig["ice"].get("status") != "complete":
            continue
        err = block["accuracy_context"][case]["mean_error_mm"]
        rows.append((case, sig["spread"]["rho"], sig["ice"]["rho"], err))
    return rows


def cohorts() -> list[dict]:
    elx = _load("results/open_lung_elastix/summary.json")["cohorts"]
    ugi = _load("results/open_lung_unigradicon/summary.json")["cohorts"]
    al = _load("results/abdomen_liver_elastix/summary.json")["cohorts"]
    dl = _load("results/dirlab_elastix/primary_9.json")["ranking"]["cohorts"]["dirlab"]["primary"]
    cp = _load("results/combined_ranker/copdgene.json")
    cp_acc = cp["context_ranking"]["cohorts"]["copd"]["primary"]["accuracy_context"]
    copd_rows = [
        (k.split(":")[1], v["spread_rho"], v["ice_rho"], cp_acc[k.split(":")[1]]["mean_error_mm"])
        for k, v in sorted(cp["per_case"].items())
    ]

    def entry(label, backbone, block):
        rows = _from_summary(block)
        reported = block["summary"]["comparators"]["ice"]["spread_minus_comparator_median"]
        return {"label": label, "backbone": backbone, "rows": rows, "reported": reported}

    out = [
        entry("Lung-DIR-QA", "elastix", elx["ldq"]["primary"]),
        entry("Lung-DIR-QA", "uniGradICON", ugi["ldq"]["primary"]),
        entry("POPI", "elastix", elx["popi"]["primary"]),
        entry("POPI", "uniGradICON", ugi["popi"]["primary"]),
        entry("DIR-Lab 4DCT", "elastix", dl),
        {"label": "DIR-Lab COPDgene", "backbone": "elastix", "rows": copd_rows, "reported": None},
        entry("Abdomen", "elastix", al["abd"]["primary"]),
        entry("Liver", "elastix", al["liv"]["primary"]),
    ]
    for c in out:
        diffs = [s - i for _, s, i, _ in c["rows"]]
        c["median"] = statistics.median(diffs)
        if c["reported"] is not None and abs(c["median"] - c["reported"]) > 1e-9:
            raise SystemExit(
                f"{c['label']} {c['backbone']}: median {c['median']} != reported {c['reported']}"
            )
    return out


def draw(data: list[dict]) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.size": 8,
            "axes.linewidth": 0.6,
            "axes.edgecolor": "#555555",
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "pdf.fonttype": 42,
        }
    )
    fig, (ax, bx) = plt.subplots(
        1, 2, figsize=(5.4, 3.0), gridspec_kw={"width_ratios": [1.15, 1.0], "wspace": 0.30}
    )

    # (a) paired differences
    n = len(data)
    for k, c in enumerate(data):
        y = n - 1 - k
        color = CLASSICAL if c["backbone"] == "elastix" else DEEP
        diffs = [s - i for _, s, i, _ in c["rows"]]
        jitter = [((j * 0.618) % 1 - 0.5) * 0.42 for j in range(len(diffs))]
        ax.scatter(diffs, [y + t for t in jitter], s=6, color=color, alpha=0.55, linewidths=0)
        ax.plot([c["median"]] * 2, [y - 0.32, y + 0.32], color="#222222", lw=1.4)
    ax.axvline(0, color="#999999", lw=0.6, zorder=0)
    ax.set_yticks(range(n))
    ax.set_yticklabels([f"{c['label']} ({len(c['rows'])})" for c in reversed(data)], fontsize=7.5)
    ax.set_xlabel(r"$\rho_{\mathrm{dis}} - \rho_{\mathrm{ICE}}$ per case")
    lo = min(min(s - i for _, s, i, _ in c["rows"]) for c in data)
    hi = max(max(s - i for _, s, i, _ in c["rows"]) for c in data)
    ax.set_xlim(lo - 0.08, hi + 0.08)  # every case is drawn
    ax.set_ylim(-0.6, n - 0.2)
    ax.spines[["top", "right"]].set_visible(False)
    ax.set_title("(a) Disagreement vs. round trip", fontsize=9, loc="left", pad=14)
    ax.annotate(
        "disagreement\nbetter",
        xy=(0.98, 1.0),
        xycoords="axes fraction",
        ha="right",
        va="top",
        fontsize=6.5,
        color="#555555",
    )
    ax.annotate(
        "round trip\nbetter",
        xy=(0.02, 1.0),
        xycoords="axes fraction",
        ha="left",
        va="top",
        fontsize=6.5,
        color="#555555",
    )

    # (b) rho against case mean error (post hoc)
    for c in data:
        color = CLASSICAL if c["backbone"] == "elastix" else DEEP
        bx.scatter(
            [e for *_, e in c["rows"]],
            [s for _, s, _, _ in c["rows"]],
            s=6,
            color=color,
            alpha=0.6,
            linewidths=0,
        )
    bx.set_xscale("log")
    bx.axhline(0, color="#999999", lw=0.6, zorder=0)
    bx.set_xlabel("Case mean error (mm, log)")
    bx.set_ylabel(r"$\rho$(disagreement)", labelpad=1)
    bx.yaxis.set_label_position("right")
    bx.yaxis.tick_right()
    rmin = min(min(s for _, s, _, _ in c["rows"]) for c in data)
    bx.set_ylim(rmin - 0.08, 1.0)  # every case is drawn
    bx.spines[["top", "left"]].set_visible(False)
    bx.set_title("(b) Ranking vs. accuracy (post hoc)", fontsize=9, loc="left", pad=14)
    bx.scatter([], [], s=10, color=CLASSICAL, label="elastix")
    bx.scatter([], [], s=10, color=DEEP, label="uniGradICON")
    bx.legend(
        loc="upper left",
        bbox_to_anchor=(0.0, -0.17),
        ncol=2,
        frameon=False,
        fontsize=7,
        handletextpad=0.2,
        columnspacing=0.8,
    )

    fig.savefig(OUT.with_suffix(".pdf"), bbox_inches="tight")
    fig.savefig(OUT.with_suffix(".png"), dpi=300, bbox_inches="tight")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    data = cohorts()
    for c in data:
        print(
            f"{c['label']:18s} {c['backbone']:12s} n={len(c['rows']):3d} "
            f"median diff {c['median']:+.3f}"
        )
    # Post hoc facts quoted in the Discussion next to Fig. 3b.
    rows = [(c["label"], case, s, e) for c in data for case, s, _, e in c["rows"]]
    accurate = [s for _, _, s, e in rows if e < 2.0]
    negative = [(lab, e) for lab, _, s, e in rows if s <= 0]
    print(f"cases with mean error < 2 mm: {len(accurate)}, all positive: {min(accurate) > 0}")
    print(
        f"cases with rho <= 0: {len(negative)}, cohorts {sorted({lab for lab, _ in negative})}, "
        f"mean error > 12 mm in {sum(e > 12 for _, e in negative)}"
    )
    if not args.check:
        draw(data)


if __name__ == "__main__":
    main()
