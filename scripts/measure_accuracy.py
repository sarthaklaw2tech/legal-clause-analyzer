"""Measure how often a clause checker agrees with the labelled test clauses.

Current notebook analyzer (default):
    python scripts/measure_accuracy.py

A rules engine, given as file:function or module:function:
    python scripts/measure_accuracy.py --engine rulebook/engine.py:check_clause

Only the Python standard library is needed.

An engine is called as check(clause_text, facts) or check(clause_text) and
returns a dict with "status" and "findings". Each finding has "act" and
"section". A clause counts as correct only if the status matches the label:
"needs_review" and "not_covered" are shown separately and never count as correct.
"""
import argparse
import ast
import csv
import importlib
import importlib.util
import inspect
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEST_SET = ROOT / "data" / "test_clauses.csv"
NOTEBOOK = ROOT / "notebooks" / "clause_analyzer.ipynb"
AREAS = ["validity", "money_tax", "data_ip", "liability_competition", "disputes"]
STATUSES = {"compliant", "non_compliant", "needs_review", "not_covered"}
STATUS_ALIASES = {"no_issue_found": "compliant"}

# Different names for the same Act. Keys are lower case without the year.
ACT_ALIASES = {
    "contract act": "indian contract act",
    "stamp act": "indian stamp act",
    "central goods and services tax act": "cgst act",
    "gst act": "cgst act",
    "foreign exchange management act": "fema",
    "micro, small and medium enterprises development act": "msmed act",
    "digital personal data protection act": "dpdp act",
    "it act": "information technology act",
    "ibc": "insolvency and bankruptcy code",
    "arbitration act": "arbitration and conciliation act",
}


def normal_act(name):
    """Return (name, year). The year matters: the 1961 and 2025 tax Acts differ."""
    name = re.sub(r"\(.*?\)", " ", str(name).lower())
    year = re.search(r"\b(1[89]|20)\d\d\b", name)
    name = re.sub(r"\b(1[89]|20)\d\d\b", " ", name)
    name = re.sub(r"^\s*the\s+", "", name).replace("&", "and").replace("income tax", "income-tax")
    name = re.sub(r"\s+", " ", name).strip(" ,.")
    return ACT_ALIASES.get(name, name), year.group() if year else None


def main_section(section):
    """'Section 12(5)' -> '12', '43A' -> '43A'. Sub-sections are not compared."""
    match = re.search(r"\d+[A-Za-z]*", str(section))
    return match.group().upper() if match else ""


def same_citation(a, b):
    (act_a, year_a), (act_b, year_b) = normal_act(a[0]), normal_act(b[0])
    return (act_a == act_b and (year_a == year_b or not year_a or not year_b)
            and main_section(a[1]) == main_section(b[1]) != "")


def accepted_citations(row):
    accepted = [(row["act"], row["section"])]
    for item in filter(None, row["also_accept"].split(";")):
        accepted.append(tuple(item.rsplit(":", 1)))
    return accepted


def notebook_checker(notebook, min_score):
    """Wrap analyze_clause from the notebook without running the other cells."""
    cells = json.loads(Path(notebook).read_text(encoding="utf-8"))["cells"]
    found = None
    for cell in cells:
        if cell["cell_type"] != "code":
            continue
        try:
            tree = ast.parse("".join(cell["source"]))
        except SyntaxError:  # cells with notebook commands such as %matplotlib
            continue
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and node.name == "analyze_clause":
                found = node
    if found is None:
        sys.exit(f"No analyze_clause function in {notebook}. Use --engine instead.")
    scope = {}
    exec(compile(ast.Module([found], []), str(notebook), "exec"), scope)

    def check(text):
        score = scope["analyze_clause"](text)["risk_score"]
        # The old analyzer gives a risk score, never an Act or section.
        return {"status": "non_compliant" if score >= min_score else "compliant",
                "findings": []}
    return check


def load_engine(spec):
    target, _, name = spec.rpartition(":")
    if not target:
        sys.exit("--engine must look like path/to/file.py:function or module:function")
    sys.path.insert(0, str(ROOT))
    if target.endswith(".py"):
        path = Path(target).resolve()
        if path.is_relative_to(ROOT):  # import as a package so relative imports work
            module = importlib.import_module(".".join(path.relative_to(ROOT).with_suffix("").parts))
        else:
            module_spec = importlib.util.spec_from_file_location(path.stem, path)
            module = importlib.util.module_from_spec(module_spec)
            sys.modules[path.stem] = module
            module_spec.loader.exec_module(module)
    else:
        module = importlib.import_module(target)
    return getattr(module, name)


def evaluate(check, rows):
    takes_facts = "facts" in inspect.signature(check).parameters
    results = []
    for row in rows:
        facts = json.loads(row["facts"]) if row["facts"] else None
        answer = check(row["clause_text"], facts=facts) if takes_facts else check(row["clause_text"])
        status = STATUS_ALIASES.get(answer["status"], answer["status"])
        if status not in STATUSES:
            sys.exit(f"{row['id']}: unknown status {answer['status']!r}")
        cited = [(f["act"], f["section"]) for f in answer.get("findings", [])]
        results.append({
            "id": row["id"], "area": row["area"],
            "expected": row["expected_status"], "got": status,
            "correct": status == row["expected_status"],
            "citation_correct": any(same_citation(c, a) for c in cited
                                    for a in accepted_citations(row)),
            "cited": "; ".join(f"{act} s.{sec}" for act, sec in cited),
        })
    return results


def summarise(results):
    bad = [r for r in results if r["expected"] == "non_compliant"]
    good = [r for r in results if r["expected"] == "compliant"]
    return {
        "clauses": len(results),
        "correct": sum(r["correct"] for r in results),
        "problems": len(bad),
        "caught": sum(r["correct"] for r in bad),
        "caught_and_cited": sum(r["correct"] and r["citation_correct"] for r in bad),
        "fine": len(good),
        "false_alarms": sum(r["got"] == "non_compliant" for r in good),
        "needs_review": sum(r["got"] == "needs_review" for r in results),
        "not_covered": sum(r["got"] == "not_covered" for r in results),
    }


def report(results):
    head = (f"{'Area':<23}{'Accuracy':>15}{'Caught':>9}{'Right law':>11}"
            f"{'False alarms':>14}{'Review':>8}{'No rule':>9}")
    lines = [head, "-" * len(head)]
    for area in AREAS + ["ALL"]:
        s = summarise([r for r in results if area in ("ALL", r["area"])])
        if not s["clauses"]:
            continue
        accuracy = f"{s['correct']}/{s['clauses']} ({s['correct'] / s['clauses']:.0%})"
        caught = f"{s['caught']}/{s['problems']}"
        cited = f"{s['caught_and_cited']}/{s['problems']}"
        alarms = f"{s['false_alarms']}/{s['fine']}"
        lines.append(f"{area:<23}{accuracy:>15}{caught:>9}{cited:>11}{alarms:>14}"
                     f"{s['needs_review']:>8}{s['not_covered']:>9}")
    lines += ["",
              "Caught: non-compliant clauses flagged as non-compliant.",
              "Right law: caught, and the Act and main section match the label.",
              "False alarms: compliant clauses flagged as non-compliant."]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--engine", help="file.py:function or module:function")
    parser.add_argument("--min-score", type=int, default=8,
                        help="notebook only: risk score that counts as non-compliant (default 8, HIGH RISK)")
    parser.add_argument("--test-set", type=Path, default=TEST_SET)
    parser.add_argument("--reviewed-only", action="store_true",
                        help="use only clauses whose review_status is approved")
    parser.add_argument("--output", type=Path, help="write the result for each clause to this CSV")
    args = parser.parse_args()

    with open(args.test_set, newline="", encoding="utf-8") as file:
        rows = list(csv.DictReader(file))
    pending = sum(r["review_status"] != "approved" for r in rows)
    if args.reviewed_only:
        rows = [r for r in rows if r["review_status"] == "approved"]
        if not rows:
            sys.exit("No clause has review_status 'approved' yet.")
    elif pending:
        print(f"Note: {pending} of {len(rows)} labels still await legal review.\n")

    check = load_engine(args.engine) if args.engine else notebook_checker(NOTEBOOK, args.min_score)
    results = evaluate(check, rows)
    print(report(results))
    if args.output:
        with open(args.output, "w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, results[0].keys(), lineterminator="\n")
            writer.writeheader()
            writer.writerows(results)


if __name__ == "__main__":
    main()
