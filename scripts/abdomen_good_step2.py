"""Step 2 of ``docs/abdomen_good_registration_protocol.md`` (liver, test half).

    python scripts/abdomen_good_step2.py run --root ROOT [--limit-gb 21.5]
    python scripts/abdomen_good_step2.py analyze --root ROOT --out results/abdomen_good/step2.json

``run`` refuses to start unless the checkout is clean and its commit is on
``origin/main``, so the setting and the analysis are merged before any test-half
landmark is read. It makes the organ masks, registers each case forward and in
reverse with the unchanged nine-member offset ensemble at the setting step 1
chose, and scores with the unchanged scoring code. Every step is its own process
and is skipped when its output exists. ``run`` prints no error and no ranking.
``analyze`` applies the frozen hypotheses once every registration has ended.

ROOT/data holds the Zenodo archives, as in ``abdomen_good_local.py``.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Any

import numpy as np

from truemargin import abdomen_good as ag
from truemargin import combined_ranker as cr
from truemargin import elastix_backbone as eb
from truemargin import review_budget

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SPLIT = REPO / "results/abdomen_good/split.json"
OLD_RECORDS = REPO / "results/abdomen_liver_elastix/cases"
LUNG_RECORDS = REPO / "results/open_lung_elastix/cases"
COHORT = "liv"
SETTING = ag.STEP2_SETTING[COHORT]
DIRECTIONS = ("forward", "reverse")
READINGS = ("primary", "sensitivity_one_based", "sensitivity_z_one_based")


def _module(name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_cases() -> list[str]:
    split = json.loads(SPLIT.read_text("utf-8"))
    return [c.split(":")[1] for c in split["test"] if c.startswith(f"{COHORT}:")]


def _local_archive(runner: Any, root: Path) -> None:
    """Read archive members from the checked local copy instead of over the network."""
    name = _module("abdomen_good_local").ZIPS[COHORT][0]

    def member(_url: str, wanted: str, attempts: int = 1) -> bytes:
        with zipfile.ZipFile(root / "data" / name) as archive:
            return archive.read(wanted)

    runner._zip_member = member


def _backbone(_cohort: str = COHORT) -> dict[str, Any]:
    return {
        "name": "elastix_Par0011_affine_bspline_liver_mask_offset_ensemble",
        "setting": SETTING.name,
        "parameter_urls": [eb.ZOO_RAW + rel for rel, _ in eb.BREATHHOLD_FILES],
        "parameter_sha256": [sha for _, sha in eb.BREATHHOLD_FILES],
        "use_multi_threading_for_metrics": False,
    }


def make_masks(root: Path, case: str) -> None:
    study = _module("abdomen_good_study")
    _local_archive(study.RUNNER, root)
    study.masks(COHORT, case, root / f"work/{case}-masks", root / "masks")


def register(root: Path, case: str, direction: str) -> dict[str, Any]:
    started = time.time()
    study, runner = _module("abdomen_good_study"), _module("open_lung_elastix_case")
    _local_archive(runner.RUNNER, root)
    work = root / f"work/{case}-{direction}"
    work.mkdir(parents=True, exist_ok=True)
    prepared = runner.RUNNER.prepare_case(COHORT, case, work)
    hashes = prepared["record"]["files_sha256"]
    masks = json.loads((root / f"masks/{COHORT}_{case}_masks.json").read_text("utf-8"))
    if masks["files_sha256"] != hashes:
        raise RuntimeError("masks were made from different source files")
    fixed, moving, key = prepared["fixed_zyx"], prepared["moving_zyx"], "fixed_mask_zyx"
    if direction == "reverse":
        fixed, moving, key = moving, fixed, "moving_mask_zyx"
    meta: dict[str, Any] = {
        "cohort": COHORT,
        "case": case,
        "direction": direction,
        "offsets_mm": eb.OFFSETS_MM.tolist(),
        "random_seeds": [eb.RANDOM_SEED_BASE + k for k in range(eb.MEMBERS)],
        **_backbone(),
        "fixed_mask": key,
        "itk_elastix": runner._elastix_version(),
        "threads": eb.THREADS,
        "files_sha256": hashes,
        "grid_size_xyz": list(prepared["grid"].size_xyz),
    }
    stem = f"{COHORT}_{case}_{direction}"
    (root / "fields").mkdir(parents=True, exist_ok=True)
    if key in masks["failed"]:
        meta.update(complete=False, member_reasons=["mask_too_small"])
    else:
        with np.load(root / f"masks/{COHORT}_{case}_masks.npz") as data:
            mask = data[key]
        _module("abdomen_good_local")._single_thread_metric()
        result = eb.run_elastix_ensemble(
            fixed,
            moving,
            spacing=prepared["spacing"],
            crop_diagonal_mm=prepared["diagonal"],
            parameter_file=study._stages(SETTING, work / "parameters"),
            fixed_mask_zyx=mask,
        )
        displacement = [float(v) for v in result.member_mean_displacement_mm]
        meta.update(
            complete=bool(result.complete),
            member_reasons=list(result.member_reasons),
            member_mean_displacement_mm=[v if np.isfinite(v) else None for v in displacement],
            member_seconds=list(result.member_seconds),
        )
        if result.complete:
            assert result.u_mean is not None and result.sigma is not None
            arrays = {"u_mean": result.u_mean.astype(np.float32)}
            if direction == "forward":
                arrays["sigma"] = result.sigma.astype(np.float32)
            np.savez_compressed(root / f"fields/{stem}.npz", **arrays)
    meta["seconds"] = round(time.time() - started, 1)
    # Written last: its presence means the job reached its own end.
    (root / f"fields/{stem}.json").write_text(json.dumps(meta, sort_keys=True) + "\n", "utf-8")
    return meta


def score(root: Path, case: str) -> None:
    runner = _module("open_lung_elastix_case")
    _local_archive(runner.RUNNER, root)
    runner._backbone_meta = _backbone
    work = root / f"work/{case}-score"
    work.mkdir(parents=True, exist_ok=True)
    runner.score(COHORT, case, root / "fields", root / "cases", work)


# --- scheduling -------------------------------------------------------------------


def _output(root: Path, step: str, case: str) -> Path:
    if step == "masks":
        return root / f"masks/{COHORT}_{case}_masks.json"
    if step == "score":
        return root / f"cases/{COHORT}_{case}.json"
    return root / f"fields/{COHORT}_{case}_{step}.json"


def _estimate_gb(voxels_m: float) -> float:
    """Step 1 peaks for this kind of setting, plus nine float32 member fields."""
    return 0.55 * voxels_m + 2.6


def _run_jobs(root: Path, jobs: list[tuple[str, str, float]], limit_gb: float) -> None:
    waiting = sorted(
        (j for j in jobs if not _output(root, j[0], j[1]).exists()), key=lambda j: -j[2]
    )
    running: dict[int, tuple[str, str, float, float, subprocess.Popen]] = {}
    while waiting or running:
        for job in list(waiting):
            used = sum(r[2] for r in running.values())
            if running and (used + job[2] > limit_gb or len(running) >= 6):
                continue
            step, case, gb = job
            command = [sys.executable, "-X", "faulthandler", __file__, "one"]
            command += ["--root", str(root), "--step", step, "--case", case]
            with (root / f"logs/{case}-{step}.log").open("a") as log:
                process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
            running[process.pid] = (step, case, gb, time.time(), process)
            waiting.remove(job)
        pid, status, usage = os.wait4(-1, 0)
        step, case, _, started, process = running.pop(pid)
        process.returncode = os.waitstatus_to_exitcode(status)
        line = {
            "job": f"{case}-{step}",
            "exit": process.returncode,
            "record": _output(root, step, case).exists(),
            "peak_gb": round(usage.ru_maxrss / 2**20, 1),
            "seconds": round(time.time() - started, 1),
            "ended": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        }
        with (root / "logs/jobs.jsonl").open("a") as stream:
            stream.write(json.dumps(line) + "\n")


def run(root: Path, limit_gb: float) -> None:
    merged, detail = _module("lung250_study").code_is_merged()
    if not merged:
        raise SystemExit(f"step 2 waits for the merge: {detail}")
    for folder in ("logs", "masks", "fields", "cases", "work"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    _module("abdomen_good_local")._check_zips(root)
    start = {
        "source_sha": detail,
        "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "platform": platform.platform(),
        "limit_gb": limit_gb,
    }
    with (root / "logs/starts.jsonl").open("a") as stream:
        stream.write(json.dumps(start) + "\n")
    cases = test_cases()
    _run_jobs(root, [("masks", c, limit_gb) for c in cases], limit_gb)
    jobs = []
    for case in cases:
        size = json.loads(_output(root, "masks", case).read_text("utf-8"))["grid_size_xyz"]
        need = _estimate_gb(float(np.prod(size)) / 1e6)
        jobs += [(d, case, need) for d in DIRECTIONS]
    _run_jobs(root, jobs, limit_gb)
    ready = [c for c in cases if all(_output(root, d, c).exists() for d in DIRECTIONS)]
    _run_jobs(root, [("score", c, 6.0) for c in ready], limit_gb)
    done = sum(_output(root, "score", c).exists() for c in cases)
    print(f"STEP2_RUN scored={done} of {len(cases)}", flush=True)


# --- analysis ---------------------------------------------------------------------


def interval(values: np.ndarray, level: float = 0.95) -> list[float]:
    """Percentile interval of the median, cases resampled with the frozen seed."""
    rng = np.random.default_rng(ag.BOOTSTRAP_SEED)
    array = np.asarray(values, dtype=np.float64)
    draws = rng.choice(array, size=(ag.BOOTSTRAP_RESAMPLES, array.size), replace=True)
    tail = (1.0 - level) / 2
    return [float(v) for v in np.quantile(np.median(draws, axis=1), [tail, 1 - tail])]


def sign_p(positive: int, total: int) -> float:
    from scipy.stats import binomtest

    return float(binomtest(positive, total, 0.5).pvalue)


def paired(differences: list[float]) -> dict[str, Any]:
    array = np.asarray(differences, dtype=np.float64)
    nonzero = int((array != 0).sum())
    better = int((array > 0).sum())
    return {
        "cases": int(array.size),
        "median_difference": float(np.median(array)),
        "median_difference_95": interval(array),
        "positive_cases": better,
        "sign_test_two_sided_p": sign_p(better, nonzero) if nonzero else None,
    }


def h1(rhos: dict[str, float], expected: list[str]) -> dict[str, Any]:
    """Primary test. A case that could not be assessed counts as not positive."""
    values = np.asarray([rhos[c] for c in expected if c in rhos], dtype=np.float64)
    missing = [c for c in expected if c not in rhos]
    if not values.size:
        return {"cases": 0, "not_assessable": missing, "passed": False}
    positive = int((values > 0).sum())
    p = sign_p(positive, len(expected))
    strict = interval(values, 1.0 - ag.STEP2_ALPHA)
    passed = (
        len(missing) <= ag.STEP2_MAX_MISSING
        and positive > len(expected) / 2
        and p < ag.STEP2_ALPHA
        and strict[0] > 0
    )
    return {
        "cases": int(values.size),
        "not_assessable": missing,
        "median_rho": float(np.median(values)),
        "median_rho_95": interval(values),
        "median_rho_97_5": strict,
        "positive_cases": positive,
        "sign_test_two_sided_p": p,
        "alpha": ag.STEP2_ALPHA,
        "passed": bool(passed),
    }


def patient_means(rhos: dict[str, float], groups: list[list[str]]) -> dict[str, float]:
    """One value per patient: the mean over that patient's assessed test cases."""
    out = {}
    for group in groups:
        mine = [c.split(":")[1] for c in group if c.startswith(f"{COHORT}:")]
        values = [rhos[c] for c in mine if c in rhos]
        if values:
            out["+".join(c for c in mine if c in rhos)] = float(np.mean(values))
    return out


def _rhos(cases: dict[str, tuple], pick) -> dict[str, float]:
    out = {k.split(":")[1]: cr.case_rho(v[0], pick(v)) for k, v in cases.items()}
    return {k: v for k, v in out.items() if np.isfinite(v)}


def disagreement_rhos(directory: Path, reading: str, expected: list[str]) -> dict[str, float]:
    """Within-case rho of disagreement. A failed reverse direction does not matter here."""
    out = {}
    for case in expected:
        path = directory / f"{COHORT}_{case}.json"
        record = json.loads(path.read_text("utf-8")) if path.exists() else {}
        if record.get("status") != "complete":
            continue
        values = record["readings"][reading]["values"]
        error = np.asarray(values["error_mm"], dtype=np.float64)
        spread = np.asarray(values["spread_mm"], dtype=np.float64)
        keep = np.isfinite(error) & np.isfinite(spread)
        rho = cr.case_rho(error[keep], spread[keep]) if keep.sum() >= 4 else float("nan")
        if np.isfinite(rho):
            out[case] = rho
    return out


def analyse(records: Path, old_records: Path, expected: list[str]) -> dict[str, Any]:
    ranker, transfer = _module("combined_ranker"), _module("abdomen_liver_transfer")
    # H1 and H2 need the forward direction only.
    spread = disagreement_rhos(records, "primary", expected)
    old = disagreement_rhos(old_records, "primary", expected)
    # H3 and the review budget compare signals on the landmarks where all are defined.
    keep = {f"{COHORT}:{c}" for c in expected}
    cases = {
        k: v for k, v in ranker.load_cases(records, f"{COHORT}_*.json").items() if k in keep
    }
    spread_shared, ice = _rhos(cases, lambda v: v[1]), _rhos(cases, lambda v: v[2])
    combined = _rhos(cases, lambda v: cr.score(v[1], v[2]))
    both = [c for c in expected if c in spread and c in old]
    result: dict[str, Any] = {
        "protocol": "docs/abdomen_good_registration_protocol.md",
        "evidence": "re-used test landmarks, new registrations, setting chosen on other patients",
        "setting": SETTING.name,
        "bootstrap": {"seed": ag.BOOTSTRAP_SEED, "resamples": ag.BOOTSTRAP_RESAMPLES},
        "expected_cases": expected,
        "H1_disagreement_ranks_error": h1(spread, expected),
    }
    if not spread or not cases:
        return result
    groups = json.loads(SPLIT.read_text("utf-8"))["groups"]
    by_patient = np.asarray(list(patient_means(spread, groups).values()))
    result["H1_by_patient_sensitivity"] = {
        "patients": int(by_patient.size),
        "median_rho": float(np.median(by_patient)),
        "median_rho_95": interval(by_patient),
    }
    result["H1_other_readings"] = {
        r: h1(disagreement_rhos(records, r, expected), expected) for r in READINGS[1:]
    }
    if both:
        h2 = paired([spread[c] - old[c] for c in both])
        h2["old_median_rho"] = float(np.median([old[c] for c in both]))
        h2["margin"] = ag.HOLDS_UP_MARGIN
        h2["holds_up"] = bool(h2["median_difference_95"][0] > ag.HOLDS_UP_MARGIN)
        h2["left_out"] = [c for c in expected if c not in both]
        result["H2_new_minus_lung_setting"] = h2
    for name, other in (("disagreement", spread_shared), ("round_trip", ice)):
        shared = [c for c in expected if c in combined and c in other]
        if shared:
            block = paired([combined[c] - other[c] for c in shared])
            block["better"] = bool(block["median_difference_95"][0] > 0)
            result[f"H3_combined_minus_{name}"] = block
    loaded = transfer._load(records, COHORT)
    loaded = {c: r for c, r in loaded.items() if c in expected and r["status"] == "complete"}
    errors, before = {}, {}
    for case, record in loaded.items():
        values = record["readings"]["primary"]["values"]
        errors[case] = np.asarray(values["error_mm"], dtype=np.float64)
        before[case] = float(np.mean(values["initial_error_mm"]))
    means = {c: float(e.mean()) for c, e in errors.items()}
    good = [c for c in expected if means.get(c, np.inf) <= ag.GOOD_BAR_MM and c in spread]
    lung = transfer.case_groups(transfer._load(LUNG_RECORDS, "ldq"), "primary", "spread")
    result["secondary"] = {
        "median_rho": {
            "disagreement": float(np.median(list(spread.values()))),
            "round_trip": float(np.median(list(ice.values()))),
            "combined": float(np.median(list(combined.values()))),
        },
        "rho_in_cases_at_or_under_3mm": {
            "cases": good,
            "median_rho": float(np.median([spread[c] for c in good])) if good else None,
            "median_rho_95": interval(np.asarray([spread[c] for c in good])) if good else None,
        },
        "review_budget": review_budget.evaluate_threshold(cases, review_budget.THRESHOLD_MM),
        "lung_fitted_90_radius": transfer.evaluate(
            transfer.case_groups(loaded, "primary", "spread"),
            transfer.fit(lung, 0.90),
            np.random.default_rng(ag.BOOTSTRAP_SEED),
        ),
        "median_case_mean_error_mm": {
            "before": float(np.median(list(before.values()))),
            "after": float(np.median(list(means.values()))),
        },
        "share_of_landmarks_under_1_5mm": float(
            np.mean(np.concatenate(list(errors.values())) < ag.SMALL_ERROR_MM)
        ),
    }
    result["per_case"] = {
        c: {
            "mean_error_mm": means.get(c),
            "initial_error_mm": before.get(c),
            "rho_disagreement": spread.get(c),
            "rho_round_trip": ice.get(c),
            "rho_combined": combined.get(c),
            "rho_disagreement_lung_setting": old.get(c),
        }
        for c in expected
    }
    return result


def analyze(root: Path, out: Path) -> dict[str, Any]:
    expected = test_cases()
    steps = (*DIRECTIONS, "score")
    absent = [f"{c}-{s}" for c in expected for s in steps if not _output(root, s, c).exists()]
    if absent:
        raise SystemExit(f"not every job has reached its own end: {absent}")
    result = analyse(root / "cases", OLD_RECORDS, expected)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(result, indent=1, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=("run", "one", "analyze"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--limit-gb", type=float, default=21.5)
    parser.add_argument("--step", choices=("masks", *DIRECTIONS, "score"))
    parser.add_argument("--case")
    parser.add_argument("--out", type=Path, default=REPO / "results/abdomen_good/step2.json")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.action == "run":
        run(root, args.limit_gb)
    elif args.action == "analyze":
        result = analyze(root, args.out)
        print(json.dumps(result["H1_disagreement_ranks_error"], indent=1))
    else:
        if args.case not in test_cases():
            raise SystemExit(f"{args.case} is not a test-half {COHORT} case")
        if args.step == "masks":
            make_masks(root, args.case)
        elif args.step == "score":
            score(root, args.case)
        else:
            register(root, args.case, args.step)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
