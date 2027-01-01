"""Measure the checker on clauses its builders did not see.

    python scripts/measure_unseen.py            the rules alone
    python scripts/measure_unseen.py --reader   as the page and the report work

Each clause in data/unseen_clauses.csv and data/unseen_clauses_fresh.csv is labelled non_compliant (breaks the law),
needs_review (risky, or depends on a fact) or compliant. The labels are drafts
until the project owner reviews them. Without --reader,
only the standard library is needed.

"Not checked" means no rule looked at the clause. It is counted on its own and is
never counted as a pass or as a catch.
"""
import argparse
import collections
import csv
import datetime
import functools
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_SETS = [ROOT / "data" / "unseen_clauses.csv", ROOT / "data" / "unseen_clauses_fresh.csv"]
AS_OF = datetime.date(2027, 1, 1)
GROUPS = [("ALL", None, None)] + [
    (value.capitalize(), column, value) for column, value in [
        ("agreement_type", "employment"), ("agreement_type", "services"),
        ("agreement_type", "lease"), ("agreement_type", "loan"),
        ("wording", "formal"), ("wording", "everyday")]]


def same_act(a, b):
    """Compare two Act names by their first two words, or by "RBI" alone."""
    words = [name.replace(",", " ").split()[:1 if name.startswith("RBI") else 2] for name in (a, b)]
    return words[0] == words[1]


def evaluate(check, rows):
    """Return the rows with the checker's answer ("got") and the Acts it said are broken."""
    results = []
    for row in rows:
        answer = check(row["clause_text"], json.loads(row["facts"]), as_of=AS_OF)
        broken = {f["act"] for f in answer["findings"] if f["verdict"] == "non_compliant"}
        results.append({**row, "got": answer["status"], "acts_broken": "; ".join(sorted(broken))})
    return results


def count(rows):
    """Count the answers for each expected label."""
    table = collections.Counter((r["expected_status"], r["got"]) for r in rows)
    total = collections.Counter(r["expected_status"] for r in rows)
    bad, risky, fine = "non_compliant", "needs_review", "compliant"
    return {
        "violations": total[bad],
        "called violation": table[bad, bad],
        "of these, right Act": sum(
            r["expected_status"] == r["got"] == bad
            and any(same_act(r["act"], act) for act in r["acts_broken"].split("; ")) for r in rows),
        "called review": table[bad, risky],
        "violations passed": table[bad, "no_issue_found"],
        "violations not checked": table[bad, "not_covered"],
        "risky": total[risky],
        "risky flagged": table[risky, risky] + table[risky, bad],
        "risky passed": table[risky, "no_issue_found"],
        "risky not checked": table[risky, "not_covered"],
        "compliant": total[fine],
        "false alarms": table[fine, bad],
        "needless reviews": table[fine, risky],
        "compliant passed": table[fine, "no_issue_found"],
        "compliant not checked": table[fine, "not_covered"],
    }


def report(results):
    columns = []
    for name, column, value in GROUPS:
        rows = [r for r in results if column is None or r[column] == value]
        columns.append((name, count(rows)))
    lines = [" " * 26 + "".join(f"{name:>12}" for name, _ in columns)]
    for key in columns[0][1]:
        indent = "" if key in ("violations", "risky", "compliant") else "  "
        lines.append(f"{indent + key:<26}" + "".join(f"{c[key]:>12}" for _, c in columns))
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--test-set", type=Path, nargs="+", default=TEST_SETS,
                        help="one or more clause files; both published sets are counted together by default")
    parser.add_argument("--reader", action="store_true",
                        help="add the everyday-wording reader, as the page and the report do (needs numpy)")
    parser.add_argument("--output", type=Path, help="write the answer for each clause to this CSV")
    args = parser.parse_args()
    sys.path.insert(0, str(ROOT))
    from rulebook import check_clause
    check = check_clause
    if args.reader:
        from meaning_reader import load_reader
        reader, note = load_reader()
        if reader is None:
            sys.exit(f"The everyday-wording reader did not load: {note}")
        check = functools.partial(check_clause, reader=reader)
    rows = []
    for path in args.test_set:
        with open(path, newline="", encoding="utf-8") as file:
            rows += csv.DictReader(file)
    results = evaluate(check, rows)
    print(report(results))
    if args.output:
        with open(args.output, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, results[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(results)


if __name__ == "__main__":
    main()
