"""Score TrueMargin's lung results on the metrics used by Ruggieri et al. 2026.

Ruggieri et al. (Phys. Med. Biol. 71(22):225018, 2026, doi:10.1088/1361-6560/aec10c) fit one
scale factor per registration engine so that a predicted error bar matches
landmark error, and report:

* landmark expected calibration error (LECE, Smolders et al. 2023, eq. 9),
* held-out log-likelihood, compared with a constant error bar,
* how well the error bar ranks landmark error (Spearman).

This script applies the same recipe to the per-landmark records already in
results/open_lung_elastix and results/open_lung_unigradicon. Nothing is
re-registered. Each signal s (ensemble spread, round-trip error, Jacobian
deviation, image residual, or a constant) becomes an error bar sigma = f * s.
f is chosen by grid search to minimise LECE on the training folds of a
5-fold split by patient and scored on the held-out patients.

Conventions (ours, stated because the source papers leave them open):

* error is the 3-D landmark distance in mm; sigma is read as the predicted
  root-mean-square of that distance, so a calibrated bin has RMSE == mean sigma;
* LECE bins predicted sigma in 0.25 mm bins over the held-out landmarks;
* the likelihood treats the error vector as isotropic Gaussian with per-axis
  scale sigma / sqrt(3), so the distance follows a Maxwell distribution;
* folds are fixed in advance: Lung-DIR-QA case k goes to fold k mod 5, and
  POPI cases (named, not numbered) go round-robin in sorted name order.

Jacobian deviation and image residual can be zero at a landmark with real
error, so a pure scale f * s gives them near-zero error bars there. Their
calibration and likelihood rows are therefore not a fair test of those signals;
only their ranking (Spearman) is reported in the result document.

Usage:  python scripts/open_lung_calibration_compare.py [--write]
"""

from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
from statistics import median

import numpy as np
from scipy.stats import spearmanr

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKBONES = {
    "elastix": "results/open_lung_elastix",
    "unigradicon": "results/open_lung_unigradicon",
}
SIGNALS = {
    "spread": "spread_mm",
    "round_trip": "ice_mm",
    "jacobian": "jacobian_deviation",
    "residual": "residual",
    "constant": None,
}
OUT_DIR = "results/open_lung_calibration"
BIN_MM = 0.25
FOLDS = 5
EXCLUDE_RMS_MM = 10.0  # 10 mm RMS TRE exclusion, as stated in the Ruggieri et al. abstract
COARSE = np.logspace(-4, 4, 161)  # factor-of-1.12 steps over 1e-4 .. 1e4


def load_cases(backbone_dir, cohort):
    rows = []
    for path in sorted(glob.glob(os.path.join(ROOT, backbone_dir, "cases", f"{cohort}_*.json"))):
        record = json.load(open(path))
        if record.get("status") != "complete":
            continue
        values = record["readings"]["primary"]["values"]
        case = record["case"]
        digits = re.fullmatch(r"case(\d+)", case)
        number = int(digits.group(1)) if digits else None
        keep = []
        for i, err in enumerate(values["error_mm"]):
            if err is None or not math.isfinite(err):
                continue
            item = {"error": float(err)}
            ok = True
            for name, key in SIGNALS.items():
                if key is None:
                    item[name] = 1.0
                    continue
                v = values[key][i]
                if v is None or not math.isfinite(v):
                    ok = False
                    break
                item[name] = abs(float(v))
            if ok:
                keep.append(item)
        if not keep:
            continue
        rms = math.sqrt(sum(p["error"] ** 2 for p in keep) / len(keep))
        rows.append({"case": case, "number": number, "points": keep, "rms_error_mm": rms})
    named = sorted(r["case"] for r in rows if r["number"] is None)
    for r in rows:
        # Lung-DIR-QA: fold = case number mod 5. POPI (named cases): sorted name order.
        r["fold"] = (r["number"] if r["number"] is not None else named.index(r["case"])) % FOLDS
    return rows


def lece(errors, sigmas):
    errors = np.asarray(errors, dtype=float)
    sigmas = np.asarray(sigmas, dtype=float)
    idx = np.floor(sigmas / BIN_MM).astype(np.int64)
    _, inverse, counts = np.unique(idx, return_inverse=True, return_counts=True)
    sq = np.bincount(inverse, weights=errors * errors)
    ss = np.bincount(inverse, weights=sigmas)
    rmse = np.sqrt(sq / counts)
    return float(np.sum(counts / errors.size * np.abs(rmse - ss / counts)))


def maxwell_loglik(errors, sigmas):
    """Mean Maxwell log-density of 3-D distances given predicted RMS sigma."""
    a = np.maximum(np.asarray(sigmas, dtype=float), 1e-9) / math.sqrt(3.0)
    e = np.maximum(np.asarray(errors, dtype=float), 1e-9)
    ll = 0.5 * math.log(2 / math.pi) + 2 * np.log(e) - e * e / (2 * a * a) - 3 * np.log(a)
    return float(np.mean(ll))


def fit_scale(points, signal):
    """Grid search for the scale f minimising LECE: coarse log grid, then a fine one."""
    errors = np.array([p["error"] for p in points])
    raw = np.array([p[signal] for p in points])

    def best_of(grid):
        scores = [lece(errors, f * raw) for f in grid]
        return float(grid[int(np.argmin(scores))])

    f = best_of(COARSE)
    return best_of(f * np.logspace(-0.05, 0.05, 41))


def spearman(x, y):
    if len(set(x)) < 2 or len(set(y)) < 2:
        return None
    return float(spearmanr(x, y).statistic)


def sign_test(wins, losses):
    n = wins + losses
    if n == 0:
        return None
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2**n
    return min(1.0, 2 * tail)


def evaluate(cases):
    result = {"cases": len(cases), "landmarks": sum(len(c["points"]) for c in cases), "signals": {}}
    held = {name: {"errors": [], "sigmas": []} for name in SIGNALS}
    per_case_ll = {name: {} for name in SIGNALS}
    scales = {name: [] for name in SIGNALS}
    for fold in range(FOLDS):
        train = [p for c in cases if c["fold"] != fold for p in c["points"]]
        test = [c for c in cases if c["fold"] == fold]
        if not train or not test:
            continue
        for name in SIGNALS:
            f = fit_scale(train, name)
            scales[name].append(f)
            for c in test:
                sig = [f * p[name] for p in c["points"]]
                err = [p["error"] for p in c["points"]]
                held[name]["errors"].extend(err)
                held[name]["sigmas"].extend(sig)
                per_case_ll[name][c["case"]] = maxwell_loglik(err, sig)
    for name in SIGNALS:
        errs, sigs = held[name]["errors"], held[name]["sigmas"]
        entry = {
            "heldout_lece_mm": lece(errs, sigs),
            "heldout_mean_loglik": maxwell_loglik(errs, sigs),
            "fold_scales": scales[name],
        }
        if name != "constant":
            per_case = [
                spearman([p["error"] for p in c["points"]], [p[name] for p in c["points"]])
                for c in cases
            ]
            per_case = [r for r in per_case if r is not None]
            pooled = spearman(
                [p["error"] for c in cases for p in c["points"]],
                [p[name] for c in cases for p in c["points"]],
            )
            wins = sum(per_case_ll[name][k] > per_case_ll["constant"][k] for k in per_case_ll[name])
            losses = sum(
                per_case_ll[name][k] < per_case_ll["constant"][k] for k in per_case_ll[name]
            )
            entry.update(
                {
                    "median_case_spearman": median(per_case) if per_case else None,
                    "min_case_spearman": min(per_case) if per_case else None,
                    "max_case_spearman": max(per_case) if per_case else None,
                    "pooled_spearman": pooled,
                    "cases_loglik_better_than_constant": wins,
                    "cases_loglik_worse_than_constant": losses,
                    "sign_test_p_vs_constant": sign_test(wins, losses),
                }
            )
        result["signals"][name] = entry
    return result


def analyze():
    out = {
        "method": "see module docstring of scripts/open_lung_calibration_compare.py",
        "comparator": {
            "citation": (
                "Ruggieri et al., Phys. Med. Biol. 71(22):225018, 2026, "
                "doi:10.1088/1361-6560/aec10c"
            ),
            "reported_lece_reference_range_mm": [0.41, 1.34],
            "reported_landmark_spearman_range": [-0.11, 0.34],
            "note": (
                "Comparator numbers are read from the published abstract, not rerun here. "
                "The abstract does not say whether its Spearman range is within-case or pooled."
            ),
        },
        "bin_mm": BIN_MM,
        "folds": FOLDS,
        "exclusion_rms_mm": EXCLUDE_RMS_MM,
        "results": {},
    }
    for backbone, directory in BACKBONES.items():
        for cohort in ("ldq", "popi"):
            cases = load_cases(directory, cohort)
            if not cases:
                continue
            kept = [c for c in cases if c["rms_error_mm"] <= EXCLUDE_RMS_MM]
            out["results"][f"{backbone}_{cohort}"] = {
                "all_cases": evaluate(cases),
                "rms_at_most_10mm": evaluate(kept) if len(kept) >= FOLDS else None,
                "excluded_cases": sorted(
                    c["case"] for c in cases if c["rms_error_mm"] > EXCLUDE_RMS_MM
                ),
            }
    return out


def render(result):
    header = [
        "Engine / data",
        "Cases",
        "Signal",
        "Held-out LECE (mm)",
        "Mean log-lik",
        "Better than constant (cases)",
        "Median case Spearman",
        "Pooled Spearman",
    ]
    lines = [
        "| " + " | ".join(header) + " |",
        "| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for key, block in result["results"].items():
        res = block["rms_at_most_10mm"] or block["all_cases"]
        for name, e in res["signals"].items():
            if name in ("jacobian", "residual"):
                continue  # zero-able signals: calibration is not a fair test (see docstring)
            cells = [key, str(res["cases"]), name]
            cells += [f"{e['heldout_lece_mm']:.2f}", f"{e['heldout_mean_loglik']:.2f}"]
            if name == "constant":
                cells += ["", "", ""]
            else:
                wins = e["cases_loglik_better_than_constant"]
                total = wins + e["cases_loglik_worse_than_constant"]
                cells += [f"{wins} of {total}", f"{e['median_case_spearman']:.2f}"]
                cells += [f"{e['pooled_spearman']:.2f}"]
            lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help=f"write {OUT_DIR}/summary.json")
    args = parser.parse_args(argv)
    result = analyze()
    if args.write:
        os.makedirs(os.path.join(ROOT, OUT_DIR), exist_ok=True)
        with open(os.path.join(ROOT, OUT_DIR, "summary.json"), "w") as fh:
            json.dump(result, fh, indent=1, sort_keys=True)
            fh.write("\n")
    print(render(result))


if __name__ == "__main__":
    main()
