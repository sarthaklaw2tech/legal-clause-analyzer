"""Measure how many problem clauses are flagged in employment, services, lease and loan agreements.

    python scripts/measure_agreement_types.py

The clauses in data/agreement_clauses.csv are made up. "Flagged" means that the
answer is non_compliant or needs_review. Each group is scored with the rules alone, and
again with the everyday-wording reader if it can run here.
"""
import csv
import datetime
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from meaning_reader import load_reader  # noqa: E402
from rulebook import check_clause  # noqa: E402

AS_OF = datetime.date(2027, 1, 1)
FLAGS = {"non_compliant", "needs_review"}


def measure(rows, reader=None):
    total = dict.fromkeys(["problems", "flagged", "acceptable", "passed", "wrongly flagged", "not checked"], 0)
    for row in rows:
        status = check_clause(row["clause_text"], json.loads(row["facts"]), as_of=AS_OF, reader=reader)["status"]
        problem = row["expected_status"] in FLAGS
        total["problems"] += problem
        total["flagged"] += problem and status in FLAGS
        total["acceptable"] += not problem
        total["passed"] += not problem and status == "no_issue_found"
        total["wrongly flagged"] += not problem and status in FLAGS
        total["not checked"] += status == "not_covered"
    return total


def main():
    with open(ROOT / "data" / "agreement_clauses.csv", newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    for wording in ("usual", "unusual"):
        chosen = [r for r in rows if r["wording"] == wording]
        for name, reader in [("rules alone", None)] + [("with the reader", r) for r in [load_reader()[0]] if r]:
            t = measure(chosen, reader)
            print(f"{wording.capitalize()} wording, {len(chosen)} clauses, {name}: "
                  f"{t['flagged']} of {t['problems']} problems flagged, "
                  f"{t['passed']} of {t['acceptable']} acceptable clauses passed, "
                  f"{t['wrongly flagged']} wrongly flagged, {t['not checked']} not checked")


if __name__ == "__main__":
    main()
