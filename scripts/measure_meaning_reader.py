"""Measure how many everyday-wording problems are flagged, with and without the meaning reader.

    python scripts/measure_meaning_reader.py
    python scripts/measure_meaning_reader.py --list    (also print each mistake)

The clauses in data/everyday_clauses.csv are made up. They were kept apart from the examples
that the reader learned from, and must never be added to those. "Flagged" means that the answer is
non_compliant or needs_review. "For the right reason" means that at least one flag is about the
problem that the clause was written to show. The same author wrote these clauses, the examples and
the topics, so expect lower figures on real contracts.
"""
import csv
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from meaning_reader import load_reader  # noqa: E402
from meaning_reader.reader import TOPICS  # noqa: E402
from rulebook import check_clause, load_rules  # noqa: E402

AS_OF = datetime.date(2027, 1, 1)
FLAGS = {"non_compliant", "needs_review"}
# Every fact is given, so that no rule is held back. A clause on no topic is tried in each agreement.
AGREEMENTS = {
    "employment": {"agreement_type": "employment", "worker": True},
    "services": {"agreement_type": "services", "supplier_size": "small", "consumer": True, "foreign_party": True},
    "lease": {"agreement_type": "lease", "state": "Maharashtra"},
    "loan": {"agreement_type": "loan", "rbi_regulated_lender": True, "individual_borrower": True},
}


def facts_to_try(row, topics, rules):
    if row["agreement_type"]:
        return [AGREEMENTS[row["agreement_type"]]]
    if not row["topic"]:
        return list(AGREEMENTS.values())
    return [{fact: values[0] for fact, values in rules[topics[row["topic"]]["rules"][0]].get("applies_when", {}).items()}]


def measure(rows, reader, use_rules=True):
    """Return (problems flagged, of those for the right reason, problems, acceptable clauses flagged,
    acceptable clauses, mistakes)."""
    topics = json.loads(TOPICS.read_text(encoding="utf-8"))
    rules = {r["id"]: r for r in load_rules()}
    # The engine leaves out what a rule already found, so the reader is measured with silent rules.
    used = list(rules.values()) if use_rules else [{**r, "checks": []} for r in rules.values()]
    counts, right, mistakes = {"problem": [0, 0], "fine": [0, 0]}, 0, []
    for row in rows:
        findings = []
        for facts in facts_to_try(row, topics, rules):
            for f in check_clause(row["text"], facts, used, AS_OF, reader)["findings"]:
                if f["verdict"] in FLAGS:
                    findings.append(f)
        counts[row["label"]][0] += bool(findings)
        counts[row["label"]][1] += 1
        if row["label"] == "problem":
            topic = topics[row["topic"]]
            right += bool({f["rule_id"] for f in findings} & {*topic["rules"], *topic.get("same_as", [])})
        if bool(findings) != (row["label"] == "problem"):
            mistakes.append((row["label"], row["topic"], row["text"], findings[0]["finding"] if findings else ""))
    return (counts["problem"][0], right, counts["problem"][1], *counts["fine"], mistakes)


def main():
    with open(ROOT / "data" / "everyday_clauses.csv", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    reader, note = load_reader()
    if reader is None:
        sys.exit(note)
    for name, which, use_rules in (("Rules alone", None, True), ("Reader alone", reader, False), ("Both", reader, True)):
        flagged, right, problems, wrong, fine, mistakes = measure(rows, which, use_rules)
        print(f"{name}: {flagged} of {problems} problems flagged ({right} for the right reason), "
              f"{wrong} of {fine} acceptable clauses wrongly flagged")
    if "--list" in sys.argv:
        for label, topic, text, finding in mistakes:
            print("Missed" if label == "problem" else "Wrong", topic or "-", text, finding, sep=" | ")


if __name__ == "__main__":
    main()
