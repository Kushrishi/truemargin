"""Power check for the AFIDs test, written before any AFIDs file is read.

Usage::

    python scripts/afids_power.py --out results/afids_round_trip/power.json

The protocol is ``docs/afids_round_trip_protocol.md``. It reuses the simulation
of ``scripts/bratsreg_power.py`` unchanged, with the counts the AFIDs data
paper publishes (Taha et al., Sci Data 2023): 72 subjects (LHSCPD 40, SNSX 32)
and 32 fiducials each. The base within-case rho is 0.31, the median rho of the
published translation ensemble on BraTS-Reg. Nothing here reads AFIDs data.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
from multiprocessing import Pool
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "bratsreg_power", Path(__file__).resolve().parent / "bratsreg_power.py"
)
assert SPEC is not None and SPEC.loader is not None
POWER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(POWER)

CASES = 72
LANDMARKS = "fixed_32"
BASE_RHO = 0.31
DELTAS = (0.0, 0.02, 0.035, 0.05, 0.077)
SIGNAL_CORRELATIONS = (0.5, 0.7, 0.85)
SEED = 20261222


def _row(job: tuple[int, float, float, int]) -> dict:
    index, c, delta, simulations = job
    POWER.CASES = CASES
    POWER.BASE_RHO = BASE_RHO
    POWER.SEED = SEED
    return POWER.run_row((index, LANDMARKS, c, delta, simulations))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--simulations", type=int, default=POWER.SIMULATIONS)
    args = parser.parse_args()
    jobs = [
        (i, c, d, args.simulations)
        for i, (c, d) in enumerate((c, d) for c in SIGNAL_CORRELATIONS for d in DELTAS)
    ]
    with Pool() as pool:
        rows = pool.map(_row, jobs)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(
            {
                "protocol": "docs/afids_round_trip_protocol.md",
                "reads_afids_data": False,
                "cases": CASES,
                "landmarks_per_case": 32,
                "base_rho": BASE_RHO,
                "between_case_sd_of_gain": POWER.TAU,
                "simulations": args.simulations,
                "bootstrap_replicates": POWER.BOOTSTRAP,
                "seed": SEED,
                "rows": rows,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
