"""Run with: python -m pytest tests/test_measure_unseen.py"""
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import measure_unseen as m  # noqa: E402
from rulebook.engine import FACTS  # noqa: E402

ROWS = []
for path in m.TEST_SETS:
    with open(path, newline="", encoding="utf-8") as file:
        ROWS += csv.DictReader(file)


def test_sets_are_unchanged_since_they_were_recorded():
    # The first was recorded before the rules were widened, the second when it was first scored.
    recorded = ["2b3187954ee2c61575836f8af03c2d487e674fe53f26937bd8313e196bb42399",
                "82f22141197d5817f7b2873815f246ed2ae80c9b0246a07a9c0bb75692f5a2c3"]
    contents = [path.read_bytes().replace(b"\r\n", b"\n") for path in m.TEST_SETS]
    assert [hashlib.sha256(content).hexdigest() for content in contents] == recorded


def test_rows_are_well_formed():
    assert len({r["id"] for r in ROWS}) == len({r["clause_text"] for r in ROWS}) == len(ROWS) == 240
    for r in ROWS:
        assert r["expected_status"] in {"non_compliant", "needs_review", "compliant"}
        assert r["wording"] in {"formal", "everyday"} and r["review_status"] == "draft"
        for fact, value in json.loads(r["facts"]).items():
            assert value in FACTS[fact], r["id"]


def test_counts():
    def row(expected, got, acts=""):
        return {"expected_status": expected, "got": got, "act": "Indian Contract Act, 1872", "acts_broken": acts}
    c = m.count([
        row("non_compliant", "non_compliant", "FEMA, 1999; Indian Contract Act, 1872"),
        row("non_compliant", "non_compliant", "Indian Stamp Act, 1899"),
        row("non_compliant", "not_covered"), row("non_compliant", "needs_review"),
        row("needs_review", "non_compliant"), row("needs_review", "no_issue_found"),
        row("compliant", "non_compliant"), row("compliant", "needs_review"), row("compliant", "not_covered")])
    assert (c["called violation"], c["of these, right Act"], c["called review"], c["violations not checked"]) == (2, 1, 1, 1)
    assert (c["risky flagged"], c["risky passed"]) == (1, 1)
    assert (c["false alarms"], c["needless reviews"], c["compliant not checked"]) == (1, 1, 1)


def test_rbi_rules_match_by_issuer():
    assert m.same_act("RBI directions", "RBI circular on penal charges, 2023")
    assert not m.same_act("Indian Contract Act, 1872", "Indian Stamp Act, 1899")
