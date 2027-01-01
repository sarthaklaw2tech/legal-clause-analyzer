"""python -m compliance_report contract.pdf"""
import argparse
import datetime
import sys
from pathlib import Path

from contract_reader import ContractReadError, read_contract

from .build import all_texts, build_report
from .facts import LABELS, ask, parse
from .layout import words
from .writers import save_report


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m compliance_report",
        description="Check a PDF or Word contract against Indian law rules and write a report. "
                    "It asks for the facts it needs, unless you give them below.")
    parser.add_argument("contract", help="a .pdf or .docx file")
    parser.add_argument("-o", "--output", help="where to save the report, ending in .docx or .md "
                                               "(default: reports/<contract name>-report.docx)")
    parser.add_argument("--date", type=datetime.date.fromisoformat, metavar="YYYY-MM-DD",
                        help="test the law as on this date (default: today)")
    parser.add_argument("--no-questions", action="store_true",
                        help="do not ask for missing facts; list them in the report")
    parser.add_argument("--rules-only", action="store_true",
                        help="do not use the everyday-wording reader")
    for fact, (_, question) in LABELS.items():
        parser.add_argument("--" + fact.replace("_", "-"), metavar="ANSWER", help=question)
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")

    facts = {}
    for fact in LABELS:
        given = getattr(args, fact)
        if given is not None:
            try:
                facts[fact] = parse(fact, given)
            except ValueError as error:
                parser.error(f"--{fact.replace('_', '-')}: {error}")
    output = Path(args.output or Path("reports") / (Path(args.contract).stem + "-report.docx"))
    if output.suffix.lower() not in (".docx", ".md"):
        parser.error("--output must end in .docx or .md")
    if output.resolve() == Path(args.contract).resolve():
        parser.error("--output would replace the contract itself")

    try:
        contract = read_contract(args.contract)
        if not args.no_questions and sys.stdin.isatty():
            facts = ask(all_texts(contract), facts, args.date)
        report = build_report(contract, facts, args.date, by_meaning=not args.rules_only)
        save_report(report, output)
    except (ContractReadError, OSError) as error:
        sys.exit(f"Error: {error}")
    except (KeyboardInterrupt, EOFError):
        sys.exit("\nStopped. No report was written.")

    counts = ", ".join(f"{sum(p.status == s for p in report.clauses)} {label.lower()}" for s, label in words(report)[0].items())
    print(f"Clauses: {counts}.")
    print(f"Terms that may be missing: {len(report.missing)}. Points to check by hand: {len(report.manual)}.")
    missing = [LABELS[f][0] for f in LABELS if f in report.facts_needed]
    if missing:
        print("Facts still missing: " + ", ".join(missing) + ".")
    print(report.meaning_reader["note"])
    for note in report.reading_notes:
        print("Note: " + note)
    if report.reviewed < report.rule_count:
        print(f"The rules are drafts. A lawyer has approved {report.reviewed} of the {report.rule_count}.")
    print(f"Report saved: {output}")


if __name__ == "__main__":
    main()
