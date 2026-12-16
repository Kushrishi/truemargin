"""Write the generated tables and figure of the open lung-CT landmark result.

Usage::

    python scripts/open_lung_report.py results/open_lung/summary.json            # rewrite
    python scripts/open_lung_report.py results/open_lung/summary.json --check    # verify

Every number in the generated block of ``docs/open_lung_landmark_result.md`` is
read from a named field of the summary file written by
``scripts/open_lung_analyze.py``. ``--check`` exits non-zero if the block in the
document differs from what the summary produces, so prose tables cannot drift
from the saved result.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DOC = Path("docs/open_lung_landmark_result.md")
FIGURE = Path("docs/figures/open_lung_case_rho.png")
BEGIN = "<!-- BEGIN GENERATED: scripts/open_lung_report.py -->"
END = "<!-- END GENERATED -->"
COHORT_LABELS = {"popi": "POPI / CREATIS", "ldq": "Lung-DIR-QA"}
SIGNAL_LABELS = {
    "spread": "Ensemble spread",
    "ice": "Inverse-consistency error",
    "residual": "Image residual",
    "jacobian": "Jacobian deviation",
    "displacement": "Displacement size",
}
VERDICTS = {
    "spread_better": "spread better",
    "comparator_better": "comparator better",
    "no_established_difference": "no established difference",
    "not_assessable": "not assessable",
}


def _f(value: Any, digits: int = 2) -> str:
    if value is None:
        return "–"
    return f"{float(value):.{digits}f}"


def _interval(values: list[float] | None) -> str:
    if not values:
        return "–"
    return f"{_f(values[0])} to {_f(values[1])}"


def _cohort_tables(name: str, data: dict[str, Any], reading: str = "primary") -> list[str]:
    block = data[reading]
    summary = block["summary"]
    lines = [
        f"#### {COHORT_LABELS[name]}" + ("" if reading == "primary" else f" ({reading})"),
        "",
        f"Assessable cases: {summary['assessable_cases']} of {summary['expected_cases']}"
        + (
            f" (not assessable: {', '.join(summary['not_assessable_case_ids'])})"
            if summary["not_assessable_case_ids"]
            else ""
        )
        + f"; landmarks analysed: {summary.get('landmarks', 0):,}.",
        "",
        "| Signal | Median case Spearman | 95% CI | Positive cases | Median normalized AURC "
        "| Blind spots | Spread minus signal (median, 95% CI) | Verdict |",
        "| --- | ---: | --- | ---: | ---: | ---: | --- | --- |",
    ]
    n = summary["assessable_cases"]
    lines.append(
        f"| {SIGNAL_LABELS['spread']} | {_f(summary.get('spread_median_rho'))} "
        f"| {_interval(summary.get('spread_median_rho_95'))} "
        f"| {summary.get('spread_positive_cases')} of {n} "
        f"| {_f(summary.get('spread_median_normalized_aurc'))} "
        f"| {summary.get('spread_blind_spots')} | target | – |"
    )
    for signal, comp in summary.get("comparators", {}).items():
        lines.append(
            f"| {SIGNAL_LABELS[signal]} | {_f(comp['median_rho'])} | – "
            f"| {comp['positive_cases']} of {comp['assessable_cases']} "
            f"| {_f(comp['median_normalized_aurc'])} | {comp['blind_spots']} "
            f"| {_f(comp['spread_minus_comparator_median'])} "
            f"({_interval(comp['spread_minus_comparator_95'])}) "
            f"| {VERDICTS[comp['verdict']]} |"
        )
    lines.append("")
    raw_p = summary.get("spread_sign_test_one_sided_p")
    p_text = "p < 0.0001" if raw_p is not None and raw_p < 1e-4 else f"p = {_f(raw_p, 4)}"
    lines.append(f"Sign test for spread (one-sided): {p_text}.")
    lines.append("")
    return lines


def _accuracy_table(summary: dict[str, Any]) -> list[str]:
    lines = [
        "| Cohort | Cases | Median of case mean error before registration (mm) "
        "| Median of case mean error after (mm) | Range of case mean error after (mm) |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for name, data in summary["cohorts"].items():
        context = data["primary"]["accuracy_context"]
        before = sorted(v["mean_initial_error_mm"] for v in context.values())
        after = sorted(v["mean_error_mm"] for v in context.values())
        if not after:
            continue

        def median(values: list[float]) -> float:
            mid = len(values) // 2
            return values[mid] if len(values) % 2 else (values[mid - 1] + values[mid]) / 2

        lines.append(
            f"| {COHORT_LABELS[name]} | {len(after)} | {_f(median(before), 1)} "
            f"| {_f(median(after), 1)} | {_f(after[0], 1)} to {_f(after[-1], 1)} |"
        )
    lines.append("")
    return lines


def _calibration_table(calibration: dict[str, Any]) -> list[str]:
    lines = [
        "| Signal | Nominal | Mean case coverage | Lowest case coverage "
        "| Median of case median radius (mm) | Largest case median radius (mm) |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for signal in ("spread", "ice", "displacement"):
        record = calibration.get(signal, {})
        for level in ("90", "95"):
            row = record.get(level)
            if row is None:
                continue
            finite = row["finite"]
            median_radius = _f(row["median_of_case_median_radius_mm"], 1) if finite else "infinite"
            max_radius = _f(row["max_case_median_radius_mm"], 1) if finite else "infinite"
            lines.append(
                f"| {SIGNAL_LABELS[signal]} | {level}% | {_f(100 * row['mean_case_coverage'], 1)}% "
                f"| {_f(100 * row['min_case_coverage'], 1)}% | {median_radius} | {max_radius} |"
            )
    used = calibration.get("spread", {})
    lines.append("")
    lines.append(
        f"Calibration cases used: {used.get('calibration_cases_used')}; "
        f"evaluation cases used: {used.get('evaluation_cases_used')}."
    )
    lines.append("")
    return lines


NAME_LABELS = {"baseline": "Baseline", "elastix": "Elastix", "unigradicon": "uniGradICON"}


def _compare_table(
    compare: dict[str, Any], names: tuple[str, str] = ("baseline", "elastix")
) -> list[str]:
    first, second = names
    a, b = NAME_LABELS.get(first, first), NAME_LABELS.get(second, second)
    lines = [
        f"| Cohort | Paired cases | Comparison | {a} median | {b} median "
        f"| {b} minus {a.lower() if a == 'Baseline' else a} (median, 95% CI) "
        f"| {b} better | Sign test p | Verdict |",
        "| --- | ---: | --- | ---: | ---: | --- | ---: | ---: | --- |",
    ]
    for name in ("ldq", "popi"):
        data = compare.get(name)
        if data is None:
            continue
        cases = data["cases"]
        rows = (
            ("accuracy_mean_error", "Case mean landmark error (mm)", "mean_error_mm"),
            ("ranking_spread_rho", "Spread vs own error (Spearman)", "spread_rho"),
        )
        for key, label, field in rows:
            part = data[key]
            if part.get("status") != "complete":
                continue
            base = [v[f"{first}_{field}"] for v in cases.values()]
            elx = [v[f"{second}_{field}"] for v in cases.values()]
            pairs = [
                (b, e) for b, e in zip(base, elx, strict=True) if b is not None and e is not None
            ]

            def median(values: list[float]) -> float:
                ordered = sorted(values)
                mid = len(ordered) // 2
                return ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2

            lines.append(
                f"| {COHORT_LABELS[name]} | {part['cases']} | {label} "
                f"| {_f(median([b for b, _ in pairs]))} | {_f(median([e for _, e in pairs]))} "
                f"| {_f(part['median_difference'])} ({_interval(part['median_difference_95'])}) "
                f"| {part[f'{second}_better_cases']} of {part['cases']} "
                f"| {_f(part['sign_test_two_sided_p'], 4)} | {part['verdict'].replace('_', ' ')} |"
            )
    lines.append("")
    for name in ("ldq", "popi"):
        data = compare.get(name)
        if data is not None and data["not_paired_case_ids"]:
            lines.append(
                f"{COHORT_LABELS[name]} cases not paired: {', '.join(data['not_paired_case_ids'])}."
            )
            lines.append("")
    return lines


def generated_block(
    summary: dict[str, Any],
    compare: dict[str, Any] | None = None,
    backbone: str = "the frozen estimator",
    names: tuple[str, str] = ("baseline", "elastix"),
    extra_compares: list[tuple[dict[str, Any], tuple[str, str]]] | None = None,
) -> str:
    lines = [BEGIN, ""]
    if compare is not None:
        first_label = (
            "the baseline" if names[0] == "baseline" else NAME_LABELS.get(names[0], names[0])
        )
        lines += [f"### Paired comparison with {first_label}", ""]
        lines += _compare_table(compare, names)
    for other, other_names in extra_compares or []:
        label = NAME_LABELS.get(other_names[0], other_names[0])
        lines += [f"### Paired comparison with {label}", ""]
        lines += _compare_table(other, other_names)
    lines += ["### Ranking of real landmark error", ""]
    for name in ("ldq", "popi"):
        lines += _cohort_tables(name, summary["cohorts"][name])
    lines += ["### Index-convention sensitivity (Lung-DIR-QA)", ""]
    lines += _cohort_tables("ldq", summary["cohorts"]["ldq"], "sensitivity_all_zero_based")
    lines += [f"### Registration accuracy of {backbone}", ""]
    lines += _accuracy_table(summary)
    lines += ["### Calibrated radii (Lung-DIR-QA, secondary)", ""]
    lines += _calibration_table(summary["cohorts"]["ldq"]["calibration"])
    lines.append(END)
    return "\n".join(lines)


def make_figure(summary: dict[str, Any], path: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    signals = [
        ("spread", "#257de0", "o"),
        ("ice", "#f47230", "s"),
        ("displacement", "#00b894", "^"),
    ]
    fig, axes = plt.subplots(
        1, 2, figsize=(10, 4.2), gridspec_kw={"width_ratios": [1, 3.2]}, sharey=True
    )
    for ax, name in zip(axes, ("popi", "ldq"), strict=True):
        cases = summary["cohorts"][name]["primary"]["cases"]
        ids = [c for c, v in cases.items() if v.get("status") == "complete"]
        ids.sort(key=lambda c: cases[c]["signals"]["spread"]["rho"] or 0.0)
        for offset, (signal, colour, marker) in zip((-0.22, 0.0, 0.22), signals, strict=True):
            xs, ys = [], []
            for x, case in enumerate(ids):
                rho = cases[case]["signals"][signal]["rho"]
                if rho is not None:
                    xs.append(x + offset)
                    ys.append(rho)
            ax.scatter(
                xs,
                ys,
                s=22,
                color=colour,
                marker=marker,
                label=SIGNAL_LABELS[signal],
                edgecolors="white",
                linewidths=0.6,
                zorder=3,
            )
        ax.axhline(0.0, color="#666666", linewidth=0.8, zorder=1)
        ax.set_xticks(range(len(ids)))
        ax.set_xticklabels([c.replace("case", "") for c in ids], fontsize=7, color="#666666")
        ax.set_title(f"{COHORT_LABELS[name]} ({len(ids)} cases)", fontsize=10, color="#191919")
        ax.grid(axis="y", color="#e5e5e5", linewidth=0.6)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.set_ylim(-1, 1)
    axes[0].set_ylabel("Within-case Spearman with landmark error", fontsize=9, color="#191919")
    axes[1].legend(loc="lower right", fontsize=8, frameon=False)
    fig.text(
        0.5, 0.01, "Cases ordered by spread correlation", ha="center", fontsize=8, color="#666666"
    )
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("summary", type=Path)
    parser.add_argument("--doc", type=Path, default=DOC)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--no-figure", action="store_true")
    parser.add_argument("--figure", type=Path, default=None, help=f"default: {FIGURE}")
    parser.add_argument("--compare", type=Path, default=None)
    parser.add_argument("--backbone", default="the frozen estimator")
    parser.add_argument("--names", nargs=2, default=("baseline", "elastix"))
    parser.add_argument(
        "--extra-compare",
        nargs=3,
        action="append",
        default=[],
        metavar=("JSON", "FIRST", "SECOND"),
    )
    args = parser.parse_args(argv)
    try:
        summary = _read_json(args.summary)
        compare = _read_json(args.compare) if args.compare is not None else None
        extras = [
            (_read_json(Path(path)), (first, second)) for path, first, second in args.extra_compare
        ]
        text = args.doc.read_text(encoding="utf-8")
    except (OSError, ValueError) as exc:
        print(f"open_lung_report.py: error: {_describe(exc)}", file=sys.stderr)
        return 2
    block = generated_block(summary, compare, args.backbone, tuple(args.names), extras)
    if BEGIN not in text or END not in text:
        print("OPEN_LUNG_REPORT missing generated-block markers", file=sys.stderr)
        return 2
    start = text.index(BEGIN)
    stop = text.index(END) + len(END)
    current = text[start:stop]
    if args.check:
        if args.figure is not None and not args.no_figure:
            print("open_lung_report.py: warning: --figure is ignored with --check", file=sys.stderr)
        if current != block:
            print(
                "OPEN_LUNG_REPORT_MISMATCH: generated tables differ from the summary",
                file=sys.stderr,
            )
            return 1
        print(f"OK open lung report: {args.doc} matches {args.summary}")
        return 0
    args.doc.write_text(text[:start] + block + text[stop:], encoding="utf-8")
    if not args.no_figure:
        make_figure(summary, args.figure if args.figure is not None else FIGURE)
    return 0


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"{path} is not valid JSON ({exc.msg}, line {exc.lineno})") from exc


def _describe(exc: Exception) -> str:
    """One line for a file or JSON error."""
    if isinstance(exc, OSError) and exc.filename is not None:
        return f"{exc.strerror}: {exc.filename}"
    return str(exc)


if __name__ == "__main__":
    sys.exit(main())
