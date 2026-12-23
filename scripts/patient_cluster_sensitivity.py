"""Post hoc sensitivity: size-matched equivariance intervals resampled by patient.

The frozen size-matched test (docs/size_matched_equivariance_protocol.md)
pooled Abdominal-DIR-QA and Liver-DIR-QA and resampled cases. 25 abdominal
scans also appear in the liver set (the authors' table), and identical fixed
headers link three more pairs. This script recomputes the reported intervals
with patients as the resampling unit. It reads the stored records only; the
frozen primary result is unchanged.

    python scripts/patient_cluster_sensitivity.py \
        --groups split.json --out results/size_matched_equivariance/patient_cluster.json

``--groups`` is results/abdomen_good/split.json from the abdomen-good-registration
branch (its "groups" and "links_table" lists); no outcome of that study is read.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

from truemargin import open_lung

ROOT = Path(__file__).resolve().parents[1]
RECORDS = ROOT / "results/size_matched_equivariance"
_spec = importlib.util.spec_from_file_location(
    "size_matched_compare", ROOT / "scripts/size_matched_compare.py"
)
smc = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(smc)


def paired_differences(first: str, second: str, selection: list[tuple[str, str]]) -> dict:
    """{'cohort:case': second rho minus first rho} for complete pairs."""
    a = smc._records(RECORDS / first)
    b = smc._records(RECORDS / second)
    out = {}
    for cohort, reading in selection:
        for key in sorted({k for k in (*a, *b) if k[0] == cohort}):
            if key not in a or key not in b:
                continue
            va, vb = smc.case_values(a[key], reading), smc.case_values(b[key], reading)
            if va is None or vb is None or va[1] is None or vb[1] is None:
                continue
            out[f"{key[0]}:{key[1]}"] = vb[1] - va[1]
    return out


def groups_from_links(cases: list[str], links: list[list[str]]) -> list[list[str]]:
    """Connected components of the link graph restricted to ``cases``."""
    parent = {c: c for c in cases}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for u, v in links:
        if u in parent and v in parent:
            parent[find(u)] = find(v)
    comp: dict[str, list[str]] = {}
    for c in cases:
        comp.setdefault(find(c), []).append(c)
    return sorted(comp.values())


def cluster_interval(
    diffs: dict[str, float],
    groups: list[list[str]],
    seed: int = open_lung.BOOTSTRAP_SEED,
    replicates: int = open_lung.BOOTSTRAP_REPLICATES,
) -> list[float]:
    """Percentile 95% interval of the median, resampling patient groups."""
    rng = np.random.default_rng(seed)
    vals = [np.array([diffs[c] for c in g]) for g in groups]
    meds = np.empty(replicates)
    for i in range(replicates):
        pick = rng.integers(0, len(vals), len(vals))
        meds[i] = np.median(np.concatenate([vals[j] for j in pick]))
    lo, hi = np.quantile(meds, [0.025, 0.975])
    return [float(lo), float(hi)]


def verdict(ci: list[float], second: str, first: str) -> str:
    if ci[0] > 0:
        return f"{second}_ranks_better"
    if ci[1] < 0:
        return f"{first}_ranks_better"
    return "no_established_difference"


def run(split: dict) -> dict:
    out = {
        "status": "post hoc sensitivity; the frozen primary (case resampling) is unchanged",
        "unit": "patient group",
        "link_sets": {
            "table_and_header": "authors' README table plus identical fixed headers",
            "table_only": "authors' README table (25 abdominal scans in the liver set)",
        },
        "comparisons": {},
    }
    for first, second in smc.PAIRS:
        key = f"{second}_minus_{first}"
        out["comparisons"][key] = {}
        for name, selection in smc.selections().items():
            diffs = paired_differences(first, second, selection)
            if not diffs:
                continue
            cases = sorted(diffs)
            row = {
                "cases": len(cases),
                "median_difference": float(np.median(list(diffs.values()))),
                "case_resampled_95": open_lung.bootstrap_median_interval(
                    np.array([diffs[c] for c in cases])
                ),
            }
            for link_name, links in (
                ("table_and_header", split["links_table"] + split["links_header"]),
                ("table_only", split["links_table"]),
            ):
                groups = groups_from_links(cases, links)
                ci = cluster_interval(diffs, groups)
                row[link_name] = {
                    "patients": len(groups),
                    "patient_resampled_95": ci,
                    "verdict": verdict(ci, second, first),
                }
            row["case_verdict"] = verdict(row["case_resampled_95"], second, first)
            out["comparisons"][key][name] = row
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--groups", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    res = run(json.loads(args.groups.read_text()))
    args.out.write_text(json.dumps(res, indent=1, sort_keys=True, allow_nan=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
