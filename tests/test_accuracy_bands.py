"""The exploratory accuracy-band JSON must match what its script computes now."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "paper" / "miua2027" / "accuracy_bands.py"


def test_accuracy_bands_up_to_date():
    spec = importlib.util.spec_from_file_location("accuracy_bands", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.main(["--check"]) == 0
