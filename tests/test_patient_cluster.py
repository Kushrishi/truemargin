import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "pcs", Path(__file__).resolve().parents[1] / "scripts/patient_cluster_sensitivity.py"
)
pcs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pcs)


def test_groups_merge_linked_cases():
    g = pcs.groups_from_links(["a", "b", "c", "d"], [["a", "b"], ["b", "c"], ["x", "d"]])
    assert sorted(map(sorted, g)) == [["a", "b", "c"], ["d"]]


def test_cluster_interval_singletons_contains_median():
    diffs = {str(i): float(i) for i in range(20)}
    ci = pcs.cluster_interval(diffs, [[k] for k in diffs], replicates=500)
    assert ci[0] < 9.5 < ci[1]
