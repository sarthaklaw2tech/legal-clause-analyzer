"""python -m contract_reader contract.pdf [--json]"""
import argparse
import json
import sys

from . import ContractReadError, read_contract

parser = argparse.ArgumentParser(prog="python -m contract_reader",
                                 description="List the clauses of a PDF or Word contract.")
parser.add_argument("file")
parser.add_argument("--json", action="store_true", help="print everything as JSON")
args = parser.parse_args()
for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(encoding="utf-8")
try:
    contract = read_contract(args.file)
except ContractReadError as e:
    sys.exit(f"Error: {e}")

if args.json:
    print(json.dumps(contract.to_dict(), ensure_ascii=False, indent=2))
else:
    print(contract.title)
    part = None
    for c in contract.clauses:
        if c.part != part:
            part = c.part
            print(f"\n[{part}]")
        print("  " * (c.level - 1) + "  ".join(x for x in (c.number, c.heading, c.text.replace("\n", " ")) if x))
        for g in c.guesses:
            print("  " * c.level + f"(guess: {g})")
    for w in contract.warnings:
        print(f"Warning: {w}", file=sys.stderr)
