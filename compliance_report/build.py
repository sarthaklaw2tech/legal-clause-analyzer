"""Run the contract reader and the rules, and gather the results for a report."""
from __future__ import annotations

import datetime
import re
from dataclasses import dataclass, field

from clause_review.review import check_answer, to_finding
from contract_reader import Contract, ContractReadError, read_contract
from contract_reader.model import MAIN
from law_library import load as load_laws, matching
from meaning_reader import load_reader
from rulebook import check_clause, check_whole_contract, load_rules, load_suggestions
from rulebook.engine import STATUSES

DEFINITIONS = re.compile(r"\bdefinitions?\b|\binterpretation\b", re.I)
LAWS_SHOWN = 4
LONG = 900  # characters of a clause that are shown in full

# For these rules, a flagged clause and a missing term are the same problem, so it is shown once.
SAME_PROBLEM = {"CCA-01", "CPY-02", "DPD-04", "LOA-08", "LSE-01", "REG-01", "REG-02", "STA-01"}


@dataclass
class Part:
    """One main clause, or another part of the document such as the signatures."""

    name: str
    text: str
    is_clause: bool = False
    section: str = ""           # the schedule, or the recitals, that it belongs to
    status: str = "not_covered"
    findings: list[dict] = field(default_factory=list)  # each has "where" and "quote" added
    laws: list = field(default_factory=list)            # the provisions that matter most for it
    ai: dict | None = None     # what clause_review.check_answer returned, if an AI read it

    @property
    def readable(self):
        """Does it hold terms that an AI should read? The title and the signatures do not."""
        return self.is_clause or bool(self.section)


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
    meaning_reader: dict        # {"state": "on" or "off", "note": what to tell the user}
    ai: str = ""                # the AI that read the clauses, if any

    @property
    def clauses(self):
        return [p for p in self.parts if p.is_clause]

    @property
    def violations_confirmed(self):
        """Has a lawyer approved every rule that calls something a violation here?"""
        return all(f["review"] == "approved" for p in self.parts for f in p.findings
                   if f["verdict"] == "non_compliant") and self.reviewed > 0


def all_texts(contract: Contract) -> list[str]:
    """Every part of the document. Some rules look for details that only the
    parties or signatures show, so leaving these out gives false "missing" results."""
    return [part.text for part, _ in _parts(contract)]


def build_report(source, facts=None, as_of=None, by_meaning=True) -> Report:
    """source is a path, or a Contract that read_contract returned.

    by_meaning also looks for problems in everyday wording, if that reader can run here.
    """
    contract = source if isinstance(source, Contract) else read_contract(source)
    facts = {k: v for k, v in (facts or {}).items() if v is not None}
    as_of = as_of or datetime.date.today()
    rules = load_rules()
    by_id = {r["id"]: r for r in rules}
    suggestions = load_suggestions()
    reader, reader_note = load_reader() if by_meaning else (None, "The everyday-wording reader was turned off for this report.")

    pairs = _parts(contract)
    if not contract.clauses:
        raise ContractReadError(f"No clauses were found in {contract.source}, so there is nothing to check.")
    for part, clause in pairs:
        result = check_clause(part.text, facts, rules, as_of, reader)
        if clause and DEFINITIONS.search(clause.heading):
            result = _each_definition_alone(result, part.text, facts, rules, as_of, reader)
        if reader:
            result = _result(reader.tidy(result["findings"]))
        part.status = result["status"]
        for finding in result["findings"]:
            rule = by_id[finding["rule_id"]]
            finding["where"], finding["quote"] = _locate(
                contract, part, clause, finding, rule, facts, as_of, reader if finding.get("found_by") == "meaning" else None)
            finding["passage"] = _passage(finding["quote"], finding["evidence"])
            finding["applies"], finding["looks_for"] = rule["applies"], rule["looks_for"]
            finding["suggestion"] = finding.get("suggestion") or suggestions.get(finding["rule_id"], "")
            part.findings.append(finding)
    _drop_repeats_in_definitions(pairs)

    whole = check_whole_contract([part.text for part, _ in pairs], facts, as_of)
    flagged = {f["rule_id"] for part, _ in pairs for f in part.findings if f["verdict"] != "no_issue_found"}
    whole["missing"] = [f for f in whole["missing"] if f["rule_id"] not in flagged & SAME_PROBLEM]
    for finding in whole["missing"] + whole["manual"]:
        finding["applies"] = by_id[finding["rule_id"]]["applies"]
        finding["looks_for"] = by_id[finding["rule_id"]]["looks_for"]
        finding["suggestion"] = suggestions.get(finding["rule_id"], "")
        finding["evidence"] = [_whole_words(e, pairs) for e in finding["evidence"]]
    notes = list(contract.warnings)
    notes += [f"{_name(c)}: {g}" for c in contract.clauses for g in c.guesses]
    parts = _join_unchecked([p for p, _ in pairs])
    for part in parts:
        if part.readable:
            part.laws = matching(part.name, part.text, facts, limit=LAWS_SHOWN)
    return Report(contract.source, contract.title or contract.source, as_of, facts, parts,
                  sorted(whole["missing"], key=severity_rank), sorted(whole["manual"], key=severity_rank),
                  whole["facts_needed"], notes, sum(r["review"] == "approved" for r in rules), len(rules),
                  {"state": "on" if reader else "off", "note": reader_note})


def add_answer(part, answer, facts, as_of):
    """Add what an AI said about one part, after checking again that its law and its quote are real."""
    possible = {p.id: p for p in load_laws() if p.possible(facts)}
    part.ai = check_answer(answer, part.text, possible)
    finding = to_finding(part.ai, as_of, facts)
    if finding:
        part.findings.append({**finding, "where": part.name, "passage": ""})
        part.findings.sort(key=lambda f: STATUSES.index(f["verdict"]))      # keeps the order within one verdict
    found = [f["verdict"] for f in part.findings] + (["no_issue_found"] if part.ai["verdict"] == "fine" else [])
    part.status = min(found, key=STATUSES.index, default="not_covered")
    return finding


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
            pairs.append((Part(_name(clause), contract.full_text(clause), clause.part == MAIN,
                               "" if clause.part == MAIN else clause.part), clause))
    if contract.closing:
        pairs.append((Part("Signatures", contract.closing), None))
    return pairs


def _result(findings):
    return {"status": findings[0]["verdict"] if findings else "not_covered", "findings": findings}


def _each_definition_alone(result, text, facts, rules, as_of, reader):
    """Definitions stand side by side without full stops, so words from two of them can look
    like one term. Keep a finding only if one line gives it by itself."""
    alone = {f["rule_id"] for line in text.split("\n") for f in check_clause(line, facts, rules, as_of, reader)["findings"]}
    return _result([f for f in result["findings"] if f["rule_id"] in alone])


def _drop_repeats_in_definitions(pairs):
    """"Default Interest means the rate in clause 3" reads to the everyday-wording reader like the
    term itself. Leave it out if the same problem is already shown in the clause that sets the term."""
    for part, clause in pairs:
        if clause and DEFINITIONS.search(clause.heading):
            elsewhere = {f["rule_id"] for other, _ in pairs if other is not part for f in other.findings
                         if f["verdict"] != "no_issue_found"}
            part.findings = [f for f in part.findings if f.get("found_by") != "meaning" or f["rule_id"] not in elsewhere]
            part.status = _result(part.findings)["status"]


def _join_unchecked(parts):
    """Show neighbouring unchecked pieces of one schedule as one part. A table can give dozens."""
    out, size = [], 1
    for part in parts:
        last = out[-1] if out else None
        if last and part.section and part.section == last.section and part.status == last.status == "not_covered":
            size += 1
            out[-1] = Part(f"{_capital(part.section)} ({size} parts)", last.text + "\n" + part.text, section=part.section)
        else:
            out.append(part)
            size = 1
    return out


def _passage(quote, evidence):
    """The words around what the rule found, if the clause is too long to read at a glance."""
    text = " ".join(quote.split())
    if len(text) <= LONG:
        return ""
    plain = text.lower().translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"', 0x2013: "-", 0x2014: "-"})
    spans = []
    for at, words in sorted((plain.find(e.lower()), e) for e in evidence):
        if at < 0:
            continue
        start, end = max(at - 200, 0), min(at + len(words) + 200, len(text))
        start = text.find(" ", start) + 1 if start else 0
        end = text.rfind(" ", 0, end) if end < len(text) else end
        if spans and start <= spans[-1][1]:
            spans[-1][1] = max(end, spans[-1][1])
        else:
            spans.append([start, end])
    if not spans:
        return ""
    return (" ".join(("… " if a else "") + text[a:b] for a, b in spans) + (" …" if spans[-1][1] < len(text) else ""))


def _capital(part):
    return part if part.isupper() else part.capitalize()


def _name(clause):
    number = clause.number
    if clause.part == MAIN:
        if number and not number[0].isalpha():
            number = f"Clause {number}"
    else:
        number = f"{_capital(clause.part)} {number}".strip()
    # "ARTICLE 7: FEES" under number 7 becomes "Clause 7. FEES".
    heading = re.sub(rf"^(?:article|clause|section)\s+{re.escape(clause.number)}\s*[:.–-]+\s*", "", clause.heading, flags=re.I) \
        if clause.number else clause.heading
    heading = "" if heading.lower() in number.lower() else heading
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


def _locate(contract, part, clause, finding, rule, facts, as_of, reader=None):
    """Name and quote the smallest sub-clauses that give the same finding by themselves."""
    def same(c):
        found = check_clause(contract.full_text(c), facts, [rule], as_of, reader)["findings"]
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
