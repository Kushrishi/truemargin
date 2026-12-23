"""Frozen choices for ``docs/abdomen_good_registration_protocol.md``.

Abdomen and liver: does disagreement still rank error when the registrations are
good? This module holds what the plan fixes before anything runs: the patient
split, the eight candidate settings, the organ-mask labels, the selection rule
and the step 1 decision. It reads no image and no landmark.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

import numpy as np

SPLIT_SEED = 20261219
BOOTSTRAP_SEED = 20261219
BOOTSTRAP_RESAMPLES = 10_000
# Abdominal-DIR-QA README (github.com/deshanyang/Abdominal-DIR-QA), copied 2026-12-18:
# abdominal case -> liver case of the same scans.
ABD_TO_LIVER = {
    1: 4,
    3: 5,
    4: 6,
    5: 7,
    6: 8,
    7: 9,
    8: 11,
    9: 12,
    10: 32,
    11: 33,
    12: 14,
    13: 34,
    14: 17,
    15: 18,
    16: 19,
    17: 20,
    18: 36,
    19: 37,
    20: 24,
    21: 26,
    22: 27,
    24: 28,
    27: 29,
    28: 30,
    30: 40,
}

TOTALSEGMENTATOR = "2.18.0"
DILATE_MM = 10.0
MIN_MASK_VOXELS = 1_000
MASK_LABELS = {
    "liv": ("liver",),
    "abd": (
        "liver",
        "spleen",
        "kidney_left",
        "kidney_right",
        "pancreas",
        "gallbladder",
        "aorta",
        "inferior_vena_cava",
        "portal_vein_and_splenic_vein",
    ),
}

GOOD_BAR_MM = 3.0
MIN_GAIN = 0.30
TIE_MM = 0.1
MAX_FAILED_SHARE = 0.10
HOLDS_UP_MARGIN = -0.15
SMALL_ERROR_MM = 1.5


@dataclass(frozen=True)
class Setting:
    bspline: str
    affine: bool
    mask: bool

    @property
    def name(self) -> str:
        return f"{self.bspline}{'+affine' if self.affine else ''}{'+mask' if self.mask else ''}"

    @property
    def cost(self) -> tuple[int, int, str]:
        stages = (1 if self.affine else 0) + (1 if self.bspline == "par0049" else 2)
        return (stages, int(self.mask), self.name)


SETTINGS = tuple(
    Setting(b, a, m) for b in ("par0049", "par0011") for a in (False, True) for m in (False, True)
)
LUNG_SETTING = Setting("par0049", False, False)  # what the earlier test used
# Fixed by step 1 (results/abdomen_good/step1.json). Abdomen reached no bar, so it has none.
STEP2_SETTING = {"liv": Setting("par0011", True, True)}
# Amendment 2: the first Holm step for two organs, kept although only liver goes on.
STEP2_ALPHA = 0.05 / 2
STEP2_MAX_MISSING = 2  # more unassessable cases than this and H1 is not established


def table_links() -> list[tuple[str, str]]:
    return [(f"liv:case{v}", f"abd:case{k}") for k, v in ABD_TO_LIVER.items()]


def header_links(headers: Mapping[str, tuple]) -> list[tuple[str, str]]:
    """Link cases whose fixed images share size, voxel size and source origin.

    ``headers`` maps ``cohort:case`` to that header key (headers only).
    """
    first: dict[tuple, str] = {}
    links = []
    for case_id in sorted(headers, key=_order):
        key = headers[case_id]
        if key in first:
            links.append((case_id, first[key]))
        else:
            first[key] = case_id
    return links


def patient_groups(
    cases: Mapping[str, Sequence[str]], matches: Iterable[tuple[str, str]]
) -> list[tuple[str, ...]]:
    """Group ``cohort:case`` ids so that one patient's pairs stay together.

    ``matches`` holds (liver id, abdominal id) pairs from the image-only match
    step. Groups are returned sorted, each group sorted, ids as ``cohort:case``.
    """
    ids = [f"{cohort}:{case}" for cohort, names in cases.items() for case in names]
    parent = {i: i for i in ids}

    def find(i: str) -> str:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for a, b in matches:
        if a not in parent or b not in parent:
            raise ValueError(f"match {a} - {b} names an unknown case")
        parent[find(a)] = find(b)
    groups: dict[str, list[str]] = {}
    for i in ids:
        groups.setdefault(find(i), []).append(i)
    return sorted(
        (tuple(sorted(g, key=_order)) for g in groups.values()), key=lambda g: _order(g[0])
    )


def _order(case_id: str) -> tuple[str, int]:
    cohort, case = case_id.split(":")
    return cohort, int("".join(ch for ch in case if ch.isdigit()))


def split(groups: Sequence[tuple[str, ...]]) -> dict[str, list[str]]:
    """Shuffle groups with the frozen seed; alternate tuning and test halves."""
    order = np.random.default_rng(SPLIT_SEED).permutation(len(groups))
    halves: dict[str, list[str]] = {"tune": [], "test": []}
    for rank, index in enumerate(order):
        halves["tune" if rank % 2 == 0 else "test"].extend(groups[int(index)])
    return {k: sorted(v, key=_order) for k, v in halves.items()}


def select(errors: Mapping[str, Sequence[float | None]]) -> dict:
    """Step 1 rule for one organ.

    ``errors`` maps a setting name to per-case mean error (mm) on the tuning
    half, ``None`` where that setting failed on the case.
    """
    by_name = {s.name: s for s in SETTINGS}
    if set(errors) != set(by_name):
        raise ValueError("need errors for exactly the eight frozen settings")
    medians: dict[str, float] = {}
    excluded = []
    for name, values in errors.items():
        values = list(values)
        failed = sum(v is None for v in values)
        if not values or failed / len(values) > MAX_FAILED_SHARE:
            excluded.append(name)
            continue
        medians[name] = float(np.median([v for v in values if v is not None]))
    if not medians:
        return {"chosen": None, "medians": medians, "excluded": excluded}
    best = min(medians.values())
    tied = [n for n, m in medians.items() if m <= best + TIE_MM]
    chosen = min(tied, key=lambda n: by_name[n].cost)
    return {"chosen": chosen, "medians": medians, "excluded": sorted(excluded)}


def step1_outcome(chosen_median: float | None, lung_median: float) -> str:
    """'good', 'better' (step 2 runs, weaker claim) or 'stop' (step 2 does not run)."""
    if chosen_median is None:
        return "stop"
    if chosen_median <= GOOD_BAR_MM:
        return "good"
    if chosen_median <= (1.0 - MIN_GAIN) * lung_median:
        return "better"
    return "stop"
