"""Checks on the structure of the report. The figures are recalculated by tools/expected_figures.py."""
import json
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "budget-gaps.SemanticModel" / "definition"


def names():
    found = {}
    for f in (MODEL / "tables").glob("*.tmdl"):
        for kind in ("column", "measure"):
            for a, b in re.findall(rf"^\t{kind} (?:'([^']+)'|(\S+))", f.read_text(encoding="utf-8"), re.M):
                found[f.stem, a or b] = kind
    return found


def test_every_field_in_the_report_exists():
    known, used = names(), 0
    for f in (ROOT / "budget-gaps.Report").rglob("visual.json"):
        roles = json.loads(f.read_text(encoding="utf-8"))["visual"].get("query", {}).get("queryState", {})
        for role in roles.values():
            for p in role["projections"]:
                (kind, v), = p["field"].items()
                assert known[v["Expression"]["SourceRef"]["Entity"], v["Property"]] == kind.lower()
                used += 1
    assert used > 30


def test_every_measure_reference_exists():
    text = (MODEL / "tables" / "Gaps.tmdl").read_text(encoding="utf-8").split("partition")[0]
    assert set(re.findall(r"\[([^\]]+)\]", text)) <= {n for (_, n) in names()}


def test_no_measure_has_the_name_of_a_column():
    low = [n.lower() for (_, n), kind in names().items() if kind == "measure"]
    assert len(low) == len(set(low))
    assert not set(low) & {n.lower() for (_, n), kind in names().items() if kind == "column"}


def test_a_gap_is_sorted_by_its_last_six_months():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    from expected_figures import kind
    budget = [5e6] * 6
    assert kind([-1e6] * 5 + [2e5], budget) == "Steady"
    assert kind([3e6, -1e6, 3e6, -1e6, 3e6, -1e6], budget) == "Swings"
    assert kind([1e4] * 6, budget) == "Small"
    assert kind([-1e6] * 6, [0] * 6) == "No budget"
