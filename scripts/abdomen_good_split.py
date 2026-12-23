"""Write the frozen patient groups and split for the good-registration plan.

Reads only the image headers already stored in the earlier abdomen and liver
records (no landmark values). Usage:
    python scripts/abdomen_good_split.py results/abdomen_liver_elastix/cases \
        results/abdomen_good/split.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from truemargin import abdomen_good as ag


def main(argv: list[str]) -> int:
    records, out = Path(argv[0]), Path(argv[1])
    headers, cases = {}, {"abd": [], "liv": []}
    for path in sorted(records.glob("*.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        case_id = f"{record['cohort']}:{record['case']}"
        cases[record["cohort"]].append(record["case"])
        g = record["fixed_geometry"]
        origin = record["source_frames"]["image1"]["origin"]
        headers[case_id] = (
            tuple(g["size_xyz"]),
            tuple(round(v, 4) for v in g["spacing_xyz"]),
            tuple(round(v, 2) for v in origin),
        )
    links = ag.table_links() + ag.header_links(headers)
    groups = ag.patient_groups(cases, links)
    halves = ag.split(groups)
    result = {
        "seed": ag.SPLIT_SEED,
        "links_table": [list(x) for x in ag.table_links()],
        "links_header": [list(x) for x in ag.header_links(headers)],
        "groups": [list(g) for g in groups],
        "tune": halves["tune"],
        "test": halves["test"],
        "counts": {
            half: {c: sum(i.startswith(c + ":") for i in ids) for c in ("abd", "liv")}
            for half, ids in halves.items()
        },
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(result["counts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
