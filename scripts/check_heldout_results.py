"""Re-derive the held-out liver and abdomen results from the saved case records.

    python scripts/check_heldout_results.py

Runs the frozen ``analyze`` step of ``scripts/abdomen_good_step2.py`` (liver, test
half) and ``scripts/abdomen_heldout_test.py`` (abdomen, held-out) on the case
records committed under ``results/abdomen_good/``, into a temporary folder, and
compares each with the committed result file. No image is downloaded and no
registration is rerun; this checks the analysis, not the registrations. Exits 1
if either result differs.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "abdomen_good"
CASES = (
    ("liver step 2", "abdomen_good_step2.py", RESULTS / "step2", RESULTS / "step2.json"),
    ("abdomen held-out", "abdomen_heldout_test.py", RESULTS / "heldout", RESULTS / "heldout.json"),
)


def _load(name: str) -> ModuleType:
    path = ROOT / "scripts" / name
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[path.stem] = module
    spec.loader.exec_module(module)
    return module


def main(argv: list[str] | None = None) -> int:
    del argv
    failed = []
    with tempfile.TemporaryDirectory() as tmp:
        for label, script, root, saved in CASES:
            module = _load(script)
            out = Path(tmp) / saved.name
            module.analyze(root, out)
            if json.loads(out.read_text(encoding="utf-8")) != json.loads(
                saved.read_text(encoding="utf-8")
            ):
                failed.append(label)
    if failed:
        print(f"FAIL held-out results: {', '.join(failed)} differ from the saved records")
        return 1
    print(
        "OK held-out results: liver step 2 (21 cases) and abdomen held-out (15 cases) "
        "reproduce from the saved case records"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
