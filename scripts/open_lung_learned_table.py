"""Write the learned-predictor tables into the learned-methods result document.

Usage::

    python scripts/open_lung_learned_table.py results/open_lung_learned
    python scripts/open_lung_learned_table.py results/open_lung_learned --check

Reads ``baseline.json``, ``elastix.json`` and ``unigradicon.json`` written by
``scripts/open_lung_learned_predictor.py`` and replaces the block between the
markers below. ``--check`` exits 1 if the document and the files disagree.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

DOC = Path("docs/open_lung_learned_result.md")
BEGIN = "<!-- BEGIN GENERATED: scripts/open_lung_learned_table.py -->"
END = "<!-- END GENERATED: scripts/open_lung_learned_table.py -->"
STUDIES = (("baseline", "Baseline"), ("elastix", "Elastix"), ("unigradicon", "uniGradICON"))
COHORTS = (("ldq", "Lung-DIR-QA (even cases)"), ("popi", "POPI / CREATIS"))
VERDICTS = {
    "learned_better": "forest better",
    "no_established_difference": "no established difference",
}


def _f(value: float | None, digits: int = 2) -> str:
    return "–" if value is None else f"{value:.{digits}f}"


def _paired(part: dict[str, Any], digits: int = 2) -> str:
    low, high = part["median_95"]
    return f"{_f(part['median'], digits)} ({_f(low, digits)} to {_f(high, digits)})"


def _verdict(part: dict[str, Any]) -> str:
    return VERDICTS.get(part["verdict"], part["verdict"].replace("_", " "))


def generated_block(results: dict[str, dict[str, Any]]) -> str:
    lines = [BEGIN, "", "### Ranking: forest against single signals", ""]
    lines += [
        "| Backbone | Cohort | Cases | Forest | Spread | ICE "
        "| Forest minus spread (95% CI) | Verdict | Forest minus ICE (95% CI) | Verdict |",
        "| --- | --- | ---: | ---: | ---: | ---: | --- | --- | --- | --- |",
    ]
    for key, label in STUDIES:
        for cohort, cohort_label in COHORTS:
            part = results[key]["cohorts"][cohort]
            spread, ice = part["learned_minus_spread_rho"], part["learned_minus_ice_rho"]
            lines.append(
                f"| {label} | {cohort_label} | {part['evaluation_cases']} "
                f"| {_f(part['median_learned_rho'])} | {_f(part['median_spread_rho'])} "
                f"| {_f(part['median_ice_rho'])} | {_paired(spread)} | {_verdict(spread)} "
                f"| {_paired(ice)} | {_verdict(ice)} |"
            )
    lines += [
        "",
        "Values are medians of within-case Spearman correlations with landmark error.",
        "",
    ]
    lines += ["### Error in millimetres: forest against a constant", ""]
    lines += [
        "| Backbone | Cohort | Cases | Forest MAE (mm) | Constant MAE (mm) "
        "| Forest minus constant (95% CI) | Verdict |",
        "| --- | --- | ---: | ---: | ---: | --- | --- |",
    ]
    for key, label in STUDIES:
        for cohort, cohort_label in COHORTS:
            part = results[key]["cohorts"][cohort]
            mae = part["learned_minus_constant_mae_mm"]
            lines.append(
                f"| {label} | {cohort_label} | {part['evaluation_cases']} "
                f"| {_f(part['median_learned_mae_mm'])} | {_f(part['median_constant_mae_mm'])} "
                f"| {_paired(mae)} | {_verdict(mae)} |"
            )
    lines += ["", "### Training data and feature importance", ""]
    lines += [
        "| Backbone | Training cases | Training landmarks | Spread | ICE | Residual "
        "| Jacobian | Displacement |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, label in STUDIES:
        r = results[key]
        imp = r["feature_importances"]
        lines.append(
            f"| {label} | {len(r['training_cases'])} | {r['training_landmarks']:,} "
            f"| {_f(imp['spread_mm'])} | {_f(imp['ice_mm'])} | {_f(imp['residual'])} "
            f"| {_f(imp['jacobian_deviation'])} | {_f(imp['displacement_mm'])} |"
        )
    missing = [
        f"{label} {cohort}: {', '.join(results[key]['cohorts'][cohort]['not_assessable_case_ids'])}"
        for key, label in STUDIES
        for cohort, _ in COHORTS
        if results[key]["cohorts"][cohort]["not_assessable_case_ids"]
    ]
    lines += ["", "Evaluation cases not used: " + ("; ".join(missing) if missing else "none") + "."]
    lines += ["", END]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("results", type=Path)
    parser.add_argument("--doc", type=Path, default=DOC)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    try:
        results = {
            key: json.loads((args.results / f"{key}.json").read_text(encoding="utf-8"))
            for key, _ in STUDIES
        }
        text = args.doc.read_text(encoding="utf-8")
    except (OSError, json.JSONDecodeError) as exc:
        print(f"open_lung_learned_table.py: error: {_describe(exc)}", file=sys.stderr)
        return 2
    block = generated_block(results)
    if BEGIN not in text or END not in text:
        print("OPEN_LUNG_LEARNED_TABLE missing markers", file=sys.stderr)
        return 2
    start, stop = text.index(BEGIN), text.index(END) + len(END)
    if args.check:
        if text[start:stop] != block:
            print("OPEN_LUNG_LEARNED_TABLE_MISMATCH", file=sys.stderr)
            return 1
        print(f"OK open lung learned table: {args.doc} matches {args.results}")
        return 0
    args.doc.write_text(text[:start] + block + text[stop:], encoding="utf-8")
    return 0


def _describe(exc: Exception) -> str:
    """One line for a file or JSON error."""
    if isinstance(exc, json.JSONDecodeError):
        return f"not valid JSON: {exc.msg} (line {exc.lineno})"
    if isinstance(exc, OSError) and exc.filename is not None:
        return f"{exc.strerror}: {exc.filename}"
    return str(exc)


if __name__ == "__main__":
    sys.exit(main())
