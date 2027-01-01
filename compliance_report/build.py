"""Run the contract reader and the rules, and gather the results for a report."""
from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field

from contract_reader import Contract, ContractReadError, read_contract
from contract_reader.model import MAIN
from rulebook import check_clause, check_whole_contract, load_rules, load_suggestions


@dataclass
class Part:
    """One main clause, or another part of the document such as the signatures."""

    name: str
    text: str
    is_clause: bool = False
    status: str = "not_covered"
    findings: list[dict] = field(default_factory=list)  # each has "where" and "quote" added


@dataclass
class Report:
    source: str
    title: str
    as_of: datetime.date
    facts: dict
    parts: list[Part]
    missing: list[dict]
    manual: list[dict]
    facts_needed: dict[str, list[str]]
    reading_notes: list[str]
    reviewed: int               # rules that a lawyer has approved
    rule_count: int

    @property
    def clauses(self):
        return [p for p in self.parts if p.is_clause]


def all_texts(contract: Contract) -> list[str]:
    """Every part of the document. Some rules look for details that only the
    parties or signatures show, so leaving these out gives false "missing" results."""
    return [part.text for part, _ in _parts(contract)]


def build_report(source, facts=None, as_of=None) -> Report:
    """source is a path, or a Contract that read_contract returned."""
    contract = source if isinstance(source, Contract) else read_contract(source)
    facts = {k: v for k, v in (facts or {}).items() if v is not None}
    as_of = as_of or datetime.date.today()
    rules = load_rules()
    by_id = {r["id"]: r for r in rules}
    suggestions = load_suggestions()

    pairs = _parts(contract)
    if not contract.clauses:
        raise ContractReadError(f"No clauses were found in {contract.source}, so there is nothing to check.")
    for part, clause in pairs:
        result = check_clause(part.text, facts, rules, as_of)
        part.status = result["status"]
        for finding in result["findings"]:
            rule = by_id[finding["rule_id"]]
            finding["where"], finding["quote"] = _locate(contract, part, clause, finding, rule, facts, as_of)
            finding["applies"], finding["looks_for"] = rule["applies"], rule["looks_for"]
            finding["suggestion"] = suggestions.get(finding["rule_id"], "")
            part.findings.append(finding)

    whole = check_whole_contract([part.text for part, _ in pairs], facts, as_of)
    for finding in whole["missing"] + whole["manual"]:
        finding["applies"] = by_id[finding["rule_id"]]["applies"]
        finding["looks_for"] = by_id[finding["rule_id"]]["looks_for"]
        finding["suggestion"] = suggestions.get(finding["rule_id"], "")
        finding["evidence"] = [_whole_words(e, pairs) for e in finding["evidence"]]
    notes = list(contract.warnings)
    notes += [f"{_name(c)}: {g}" for c in contract.clauses for g in c.guesses]
    return Report(contract.source, contract.title or contract.source, as_of, facts, [p for p, _ in pairs],
                  sorted(whole["missing"], key=severity_rank), sorted(whole["manual"], key=severity_rank),
                  whole["facts_needed"], notes, sum(r["review"] == "approved" for r in rules), len(rules))


def severity_rank(finding):
    order = ["Critical", "High", "Medium", "Low"]
    first = finding["severity"].replace(",", " ").split()[0]
    return order.index(first) if first in order else len(order)


def _parts(contract):
    """(Part, clause or None) for the whole document, in order."""
    pairs = []
    opening = "\n".join(x for x in (contract.title, contract.preamble) if x)
    if opening:
        pairs.append((Part("Title and opening", opening), None))
    for clause in contract.clauses:
        if clause.level == 1:
            pairs.append((Part(_name(clause), contract.full_text(clause), clause.part == MAIN), clause))
    if contract.closing:
        pairs.append((Part("Signatures", contract.closing), None))
    return pairs


def _name(clause):
    number = clause.number
    if clause.part == MAIN:
        if number and not number[0].isalpha():
            number = f"Clause {number}"
    else:
        part = clause.part if clause.part.isupper() else clause.part.capitalize()
        number = f"{part} {number}".strip()
    heading = "" if clause.heading.lower() in number.lower() else clause.heading
    if not clause.number and not clause.heading:
        words = clause.text.split()
        heading = " ".join(words[:6]) + (" ..." if len(words) > 6 else "")
    return ". ".join(x for x in (number, heading) if x)


def _whole_words(words, pairs):
    """The rules can match part of a word, such as "stamp dut". Show the full words."""
    for part, _ in pairs:
        m = re.search(r"\w*" + re.escape(words) + r"\w*", " ".join(part.text.split()), re.I)
        if m:
            return m[0]
    return words


def _locate(contract, part, clause, finding, rule, facts, as_of):
    """Name and quote the smallest sub-clauses that give the same finding by themselves."""
    def same(c):
        found = check_clause(contract.full_text(c), facts, [rule], as_of)["findings"]
        return bool(found) and found[0]["finding"] == finding["finding"]

    def narrow(c):
        start = next(i for i, other in enumerate(contract.clauses) if other is c)
        hits = []
        for child in contract.clauses[start + 1:]:
            if child.level <= c.level or child.part != c.part:
                break
            if contract.clauses[child.parent] is c and same(child):
                hits += narrow(child)
        return hits or [c]

    if clause is None:
        return part.name, part.text
    hits = narrow(clause)
    if hits == [clause]:
        return part.name, part.text
    return "; ".join(_name(c) for c in hits), "\n".join(contract.full_text(c) for c in hits)
