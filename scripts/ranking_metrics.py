"""Post-hoc risk-coverage and sparsification summary of saved calibration-study outputs.

This is a descriptive re-analysis of numbers already saved in the repository. It is
not a new experiment: no image is read, no registration is run, nothing is refitted
and no saved record is changed. The metrics were chosen after all outcomes were known.

Input: the 60 saved anatomy records of the calibration study (30 calibration and
30 evaluation anatomies, prostate MRI, one synthetic deformation each, 50 sampled
locations each). Every record holds the known error, the nine-member ensemble
spread and, when the reverse registrations succeeded, the inverse-consistency error
at each location. The 1,500-location known-deformation ranking study is not
re-analysed here: its per-location values are not saved in the repository.

Definitions (per anatomy, locations ranked by an uncertainty signal):

* risk-coverage curve: for m = 1..n, the mean known error of the m locations with
  the lowest signal. Tied signal values are averaged over every order of the tie.
* AURC: the mean of that curve over m = 1..n (coverage m/n).
* oracle AURC: the same curve when locations are ranked by the known error itself.
* random AURC: the expected AURC of a random ranking, equal to the mean error.
* excess AURC: AURC minus oracle AURC (0 is a perfect ranking).
* normalized AURC: excess AURC divided by (random AURC minus oracle AURC); 0 is the
  oracle, 1 is a random ranking, and values above 1 are worse than random.
* sparsification curve: mean error of the locations kept after removing a fraction
  of the highest-signal locations, divided by the mean error of all locations.
* AUSE: the mean gap between a signal's sparsification curve and the oracle's,
  over k = 0..n-1 removed locations. It equals excess AURC divided by mean error.
* Spearman: within-anatomy rank correlation between the signal and known error,
  reported for context next to the ranking study's anatomy-level summaries.

Anatomies are weighted equally; locations are not treated as independent samples.
The paired spread-versus-ICE comparison uses only anatomies where ICE is available.
"""

import argparse
import hashlib
import json
import math
import statistics
import struct
import sys
from pathlib import Path

SIGNALS = {"spread": "sigma_mm", "ice": "ice_mm"}
SPARSIFICATION_FRACTIONS = (0.1, 0.25, 0.5)
STUDY_PARTS = {
    "calibration": ("results/m6_phase_a", "phase-a-shards", "m6_phase_a"),
    "evaluation": ("results/m6_phase_b", "phase-b-shards", "m6_phase_b"),
}
N_POINTS = 50
DEFAULT_OUTPUT = "results/m6_exploratory/ranking_metrics.json"


def _validate(errors, scores):
    if len(errors) == 0 or len(errors) != len(scores):
        raise ValueError("errors and scores must be non-empty and the same length")
    for value in errors:
        if not math.isfinite(value) or value < 0:
            raise ValueError("known errors must be finite and non-negative")
    for value in scores:
        if not math.isfinite(value):
            raise ValueError("uncertainty scores must be finite")


def risk_curve(errors, scores):
    """Mean error of the m lowest-score locations, m = 1..n; ties are averaged."""
    _validate(errors, scores)
    order = sorted(range(len(errors)), key=lambda index: scores[index])
    curve = []
    kept_sum = 0.0
    kept = 0
    start = 0
    while start < len(order):
        stop = start
        while stop < len(order) and scores[order[stop]] == scores[order[start]]:
            stop += 1
        block = [errors[index] for index in order[start:stop]]
        block_mean = math.fsum(block) / len(block)
        for extra in range(1, len(block) + 1):
            curve.append((kept_sum + extra * block_mean) / (kept + extra))
        kept_sum += math.fsum(block)
        kept += len(block)
        start = stop
    return curve


def aurc(errors, scores):
    return math.fsum(risk_curve(errors, scores)) / len(errors)


def sparsification_curve(errors, scores):
    """Kept-error ratio after removing k = 0..n-1 highest-score locations."""
    curve = risk_curve(errors, scores)
    overall = curve[-1]
    if overall == 0:
        raise ValueError("sparsification is undefined when every known error is zero")
    return [value / overall for value in reversed(curve)]


def ause(errors, scores):
    signal = sparsification_curve(errors, scores)
    oracle = sparsification_curve(errors, errors)
    return math.fsum(s - o for s, o in zip(signal, oracle, strict=True)) / len(errors)


def kept_error_ratio(errors, scores, fraction):
    """Kept-error ratio after removing round(fraction * n) highest-score locations."""
    removed = round(fraction * len(errors))
    if not 0 <= removed < len(errors):
        raise ValueError("fraction must leave at least one location")
    return sparsification_curve(errors, scores)[removed]


def _average_ranks(values):
    order = sorted(range(len(values)), key=lambda index: values[index])
    ranks = [0.0] * len(values)
    start = 0
    while start < len(order):
        stop = start
        while stop < len(order) and values[order[stop]] == values[order[start]]:
            stop += 1
        for index in order[start:stop]:
            ranks[index] = (start + stop + 1) / 2
        start = stop
    return ranks


def spearman(errors, scores):
    """Spearman rank correlation with average ranks for ties."""
    _validate(errors, scores)
    x, y = _average_ranks(scores), _average_ranks(errors)
    mx, my = statistics.fmean(x), statistics.fmean(y)
    sxy = math.fsum((a - mx) * (b - my) for a, b in zip(x, y, strict=True))
    sxx = math.fsum((a - mx) ** 2 for a in x)
    syy = math.fsum((b - my) ** 2 for b in y)
    if sxx == 0 or syy == 0:
        raise ValueError("Spearman correlation is undefined for constant input")
    return sxy / math.sqrt(sxx * syy)


def signal_metrics(errors, scores):
    oracle = aurc(errors, errors)
    random_value = math.fsum(errors) / len(errors)
    value = aurc(errors, scores)
    if random_value == oracle:
        raise ValueError("normalized AURC is undefined when all known errors are equal")
    return {
        "aurc_mm": value,
        "excess_aurc_mm": value - oracle,
        "normalized_aurc": (value - oracle) / (random_value - oracle),
        "ause": ause(errors, scores),
        "spearman": spearman(errors, scores),
        "kept_error_ratio": {
            f"{fraction:.2f}": kept_error_ratio(errors, scores, fraction)
            for fraction in SPARSIFICATION_FRACTIONS
        },
    }


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _vector_hash(values):
    header = json.dumps({"dtype": "<f8", "shape": [len(values)]}, sort_keys=True).encode()
    return hashlib.sha256(
        header + b"\0" + struct.pack("<" + "d" * len(values), *values)
    ).hexdigest()


def load_records(root):
    """Load the 60 saved anatomy records after checking file and vector hashes."""
    split = json.loads((root / "research/M6_SPLIT.json").read_text())
    records = []
    input_hashes = {}
    for part, (bundle, shard_dir, output_dir) in STUDY_PARTS.items():
        bundle_root = root / bundle
        manifest = bundle_root / "outputs" / output_dir / f"{output_dir}_shards.sha256"
        expected_files = {}
        for line in manifest.read_text().splitlines():
            digest, relative = line.split(None, 1)
            expected_files[relative.strip()] = digest
        input_hashes[str(manifest.relative_to(root))] = _sha256(manifest)
        expected_patients = {
            patient for roles in split["roles"].values() for patient in roles[part]
        }
        found = set()
        for path in sorted((bundle_root / shard_dir / "shards").glob("*.json")):
            relative = str(path.relative_to(bundle_root))
            if expected_files.get(relative) != _sha256(path):
                raise ValueError(f"saved record does not match its manifest: {relative}")
            record = json.loads(path.read_text())
            patient = record["patient_id"]
            if patient not in expected_patients or patient in found:
                raise ValueError(f"unexpected or duplicate anatomy: {patient}")
            found.add(patient)
            for key in ("known_error_mm", "sigma_mm", "ice_mm"):
                expected = record["hashes"][key]
                if expected is None:
                    if key != "ice_mm" or record["ice_complete"] or record[key]:
                        raise ValueError(f"missing vector without a recorded ICE failure: {key}")
                elif _vector_hash(record[key]) != expected:
                    raise ValueError(f"vector hash mismatch: {patient}/{key}")
            if not record["primary_complete"] or len(record["known_error_mm"]) != N_POINTS:
                raise ValueError(f"incomplete primary record: {patient}")
            records.append(
                {
                    "patient": patient,
                    "part": part,
                    "source": record["source_key"],
                    "known_error_mm": record["known_error_mm"],
                    "sigma_mm": record["sigma_mm"],
                    "ice_mm": record["ice_mm"] if record["ice_complete"] else None,
                }
            )
        if found != expected_patients:
            raise ValueError(f"{part} cohort does not match the saved split")
    return records, input_hashes


def _summary(rows, signal):
    values = [row[signal] for row in rows]
    out = {"anatomies": len(values)}
    for key in ("excess_aurc_mm", "normalized_aurc", "ause", "spearman"):
        series = [value[key] for value in values]
        out[f"median_{key}"] = statistics.median(series)
        out[f"mean_{key}"] = statistics.fmean(series)
    out["anatomies_worse_than_random"] = sum(value["normalized_aurc"] > 1 for value in values)
    out["mean_kept_error_ratio"] = {
        fraction: statistics.fmean(value["kept_error_ratio"][fraction] for value in values)
        for fraction in values[0]["kept_error_ratio"]
    }
    return out


def _paired(rows):
    differences = [row["spread"]["excess_aurc_mm"] - row["ice"]["excess_aurc_mm"] for row in rows]
    normalized = [row["spread"]["normalized_aurc"] - row["ice"]["normalized_aurc"] for row in rows]
    return {
        "anatomies": len(rows),
        "median_spread_minus_ice_excess_aurc_mm": statistics.median(differences),
        "median_spread_minus_ice_normalized_aurc": statistics.median(normalized),
        "anatomies_spread_ranks_better": sum(value < 0 for value in differences),
        "anatomies_ice_ranks_better": sum(value > 0 for value in differences),
        "anatomies_tied": sum(value == 0 for value in differences),
    }


def _group(rows):
    paired = [row for row in rows if "ice" in row]
    return {
        "spread_all_anatomies": _summary(rows, "spread"),
        "paired": {
            "spread": _summary(paired, "spread"),
            "ice": _summary(paired, "ice"),
            "comparison": _paired(paired),
            "oracle_mean_kept_error_ratio": {
                fraction: statistics.fmean(
                    row["oracle_kept_error_ratio"][fraction] for row in paired
                )
                for fraction in paired[0]["oracle_kept_error_ratio"]
            },
        },
    }


def analyze(root):
    records, input_hashes = load_records(root)
    rows = []
    for record in records:
        errors = record["known_error_mm"]
        row = {
            "patient": record["patient"],
            "part": record["part"],
            "source": record["source"],
            "mean_error_mm": math.fsum(errors) / len(errors),
            "oracle_aurc_mm": aurc(errors, errors),
            "oracle_kept_error_ratio": {
                f"{fraction:.2f}": kept_error_ratio(errors, errors, fraction)
                for fraction in SPARSIFICATION_FRACTIONS
            },
            "spread": signal_metrics(errors, record["sigma_mm"]),
        }
        if record["ice_mm"] is not None:
            row["ice"] = signal_metrics(errors, record["ice_mm"])
        rows.append(row)
    rows.sort(key=lambda row: (row["part"], row["patient"]))
    return {
        "analysis": "post-hoc ranking metrics from saved calibration-study records",
        "boundary": (
            "Descriptive re-analysis of saved outputs chosen after outcomes were known. "
            "No registration rerun, refit, exclusion or change to any saved record. "
            "Not a confirmatory test; anatomies are weighted equally."
        ),
        "inputs": input_hashes,
        "summary": {
            "all": _group(rows),
            "calibration": _group([row for row in rows if row["part"] == "calibration"]),
            "evaluation": _group([row for row in rows if row["part"] == "evaluation"]),
        },
        "per_anatomy": rows,
    }


def render(result):
    return json.dumps(result, indent=2, sort_keys=True) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("root", nargs="?", default=".", type=Path, help="repository root")
    parser.add_argument("--output", type=Path, help="write the JSON result to this path")
    parser.add_argument(
        "--check", action="store_true", help=f"fail unless {DEFAULT_OUTPUT} matches a fresh run"
    )
    parser.add_argument("--json", action="store_true", help="print the paired summary as JSON")
    args = parser.parse_args(argv)
    try:
        text = render(analyze(args.root))
        saved = (args.root / DEFAULT_OUTPUT).read_text() if args.check else None
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ranking_metrics.py: error: {_describe(exc)}", file=sys.stderr)
        return 2
    if args.check:
        if saved != text:
            print(f"MISMATCH: {DEFAULT_OUTPUT} differs from a fresh run", file=sys.stderr)
            return 1
        print(f"MATCH: {DEFAULT_OUTPUT} reproduces from the saved records")
        return 0
    if args.output:
        args.output.write_text(text)
    summary = json.loads(text)["summary"]["all"]["paired"]
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        where = f"written to {args.output}" if args.output else "not saved (use --output)"
        print(f"OK ranking metrics: computed, {where}; --json prints the paired summary")
    return 0


def _describe(exc: Exception) -> str:
    """One line for a file or JSON error."""
    if isinstance(exc, json.JSONDecodeError):
        return f"not valid JSON: {exc.msg} (line {exc.lineno})"
    if isinstance(exc, OSError) and exc.filename is not None:
        return f"{exc.strerror}: {exc.filename}"
    return str(exc)


if __name__ == "__main__":
    raise SystemExit(main())
