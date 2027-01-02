"""Decide what the report says. The result is a list of blocks that any writer can print:

    ("title", text)  ("heading", text)  ("subheading", text)  ("para", text)  ("notice", text)
    ("bullets", [text, ...])  ("table", headers, rows)  ("fields", [(name, value), ...])
"""
import re

from rulebook.engine import FACTS

from .facts import LABELS, show

NAME = "Legal Compliance Checker for Contracts and Agreements"  # the page and the README also show it
LIKELY = "Likely violation, check with a lawyer"  # until a lawyer has approved the rule
STATUS = {
    "non_compliant": "Violates the law",
    "needs_review": "Needs review",
    "no_issue_found": "No issue found",
    "not_covered": "Not checked",
}
MEANING = {
    "non_compliant": "A rule says that the wording breaks the law.",
    "needs_review": "The answer depends on a missing fact, an unconfirmed source, a law not yet in force, or judgement.",
    "no_issue_found": "A rule or the AI looked at it and found no problem. A problem can remain.",
    "not_covered": "No rule looked at it, and no AI read it. This is not a pass. Read it yourself.",
}


def words(report):
    """What to call each status in this report, and what it means."""
    if report.violations_confirmed:
        return STATUS, MEANING
    return ({**STATUS, "non_compliant": LIKELY},
            {**MEANING, "non_compliant": "A draft rule says that the wording breaks the law. No lawyer has approved that "
                                         "rule yet, and it can be wrong."})


def law(finding):
    section = finding["section"]
    if section[:1].isdigit():
        section = ("sections " if re.search(r", \d", section) else "section ") + section
    return ", ".join(x for x in (finding["act"], section) if x)


def review_note(finding):
    reviewed = finding["review"].capitalize()
    if finding.get("found_by") == "ai":
        return f"Found by AI. {reviewed}. The law comes from the library of this program, in its own words"
    return f"{finding['rule_id']}. {reviewed}. Source checked: {finding['source_check']}"


def layout(report):
    blocks = [("title", "Compliance report: " + report.title)]
    blocks.append(("para", f"Made with {NAME}. Checked against Indian law."))
    blocks.append(("para", f"File: {report.source}. Law tested as on {report.as_of.day} {report.as_of:%B %Y}."))
    notice = "This is a first screen for a lawyer to check. It is not legal advice."
    if report.reviewed < report.rule_count:
        notice = (f"NOT YET REVIEWED: the rules and suggestions in this report are drafts. A lawyer has approved {report.reviewed} "
                  f"of the {report.rule_count} rules. In tests, only about half of the findings on real documents were fair. " + notice)
    blocks.append(("notice", notice + " It can miss problems, above all those written in an unusual way."))
    blocks.append(("para", report.meaning_reader["note"]))
    if report.ai:
        blocks.append(("para", f"Each clause was also read by an AI ({report.ai}). It can be wrong, and it can miss problems. "
                               "What it found is marked “Found by AI”."))
    blocks += _summary(report) + _facts(report) + _clauses(report) + _missing(report) + _manual(report)
    if report.reading_notes:
        blocks += [("heading", "Notes on reading the file"),
                   ("para", "Check these against the original. They can affect the results above."),
                   ("bullets", report.reading_notes)]
    return blocks


def _summary(report):
    status, meaning = words(report)
    others = [p for p in report.parts if not p.is_clause]
    rows = [(label, str(sum(p.status == s for p in report.clauses)), str(sum(p.status == s for p in others)), meaning[s])
            for s, label in status.items()]
    return [("heading", "1. Summary"),
            ("table", ("Result", "Clauses", "Other parts", "What it means"), rows),
            ("para", f"Terms that may be missing: {len(report.missing)}. Points to check by hand: {len(report.manual)}. "
                     "Other parts are the opening, recitals, schedules and signatures.")]


def _facts(report):
    rows = []
    for fact, (name, _) in LABELS.items():
        waiting = report.facts_needed.get(fact, [])
        if fact in report.facts:
            rows.append((name, show(report.facts[fact]), ""))
        elif waiting:
            count = f"{len(waiting)} rule{'s' * (len(waiting) != 1)}"
            rows.append((name, "MISSING", f"{count} could not be fully applied: {', '.join(waiting)}"))
    blocks = [("heading", "2. Facts used"),
              ("para", "These were given by the person who ran the report. They were not checked against the contract."),
              ("table", ("Fact", "Answer", "Effect"), rows)]
    if report.facts.get("state") == "Other":
        blocks.append(("para", "There is no stamp duty table for this State, so the rate must be found separately."))
    return blocks


def _clauses(report):
    status, _ = words(report)
    blocks = [("heading", "3. Clause by clause"),
              ("table", ("Part of the contract", "Result", "Finding"),
               [(p.name, status[p.status], "\n".join(f"{f['finding']} ({law(f)})" for f in p.findings) or "-")
                for p in report.parts])]
    for part in report.parts:
        if not part.findings and not part.laws:
            continue
        blocks.append(("subheading", f"{part.name}: {status[part.status]}"))
        if part.ai and part.ai["verdict"] not in ("violation", "risk"):
            blocks.append(("para", "AI reading: " + part.ai["reason"]))
        if part.laws:
            blocks.append(("para", "Laws that matter here: " + "; ".join(f"{p.name} ({p.title})" for p in part.laws) + "."))
        for f in part.findings:
            settled = f["verdict"] == "no_issue_found"
            blocks.append(("fields", [
                ("Result", status[f["verdict"]] + ("" if settled or not f["severity"] else f". Severity: {f['severity']}")),
                ("Law", law(f)),
                ("Finding", f["finding"]),
                *([("Tested for", f["looks_for"]), ("Why it matters", f["reason"])] if settled
                  else [("Reason", f["reason"]), *_change(f)]),
                *([("Applies to", f["applies"])] if f["applies"] else []),
                *_depends(f),
                ("Where", f["where"]),
                ("Wording", f"{f['passage']}\n(Part of a long clause)" if f["passage"] else f["quote"]),
                *_common(f)]))
    return blocks


def _change(f):
    return [("What to change", f["suggestion"])] if f.get("suggestion") else []


def _depends(f):
    if not f["depends_on"]:
        return []
    text = "; ".join(f"{LABELS[fact][0]}: {' or '.join(show(v) for v in values)}"
                     for fact, values in f["depends_on"].items() if values != FACTS[fact])
    return [("Only if", f"{text}. This fact was not given.")]


def _common(f):
    fields = [("Notes", "\n".join(f["assumptions"]))] if f["assumptions"] else []
    sources = "\n".join(f"{s['name']}: {s['url']}" if s.get("url") else s["name"] for s in f["sources"])
    return fields + [("Rule", review_note(f)), ("Source", sources or f["citation"])]


def _missing(report):
    blocks = [("heading", "4. Terms that may be missing")]
    if not report.missing:
        return blocks + [("para", "The rules that ran found no missing terms. That does not show that the contract is complete.")]
    blocks.append(("para", "No part of the contract that could be read has wording the rule expects. All of these need review."))
    for f in report.missing:
        blocks += [("subheading", f["finding"]),
                   ("fields", [("Result", f"Needs review. Severity: {f['severity']}"), ("Law", law(f)),
                               ("Reason", f["reason"]), *_change(f), ("Applies to", f["applies"]),
                               *([("Words that led here", ", ".join(f["evidence"]))] if f["evidence"] else []),
                               *_common(f)])]
    return blocks


def _manual(report):
    blocks = [("heading", "5. Points to check by hand"),
              ("para", "These rules apply, but the wording alone cannot settle them. They were not tested.")]
    if not report.manual:
        return blocks[:1] + [("para", "None of the rules that ran needs a check by hand.")]
    for f in report.manual:
        fields = [("Result", f"Not tested. Severity: {f['severity']}"), ("Law", law(f)),
                  ("Problem to look for", f["looks_for"]), ("Why it matters", f["reason"]),
                  *([("What to do", f["suggestion"])] if f.get("suggestion") else []), ("Applies to", f["applies"])]
        if f.get("rates"):
            fields.append(("State rate", _rates(report.facts, f["rates"])))
        blocks += [("subheading", f"{law(f)}: {f['applies']}"), ("fields", fields + _common(f))]
    return blocks


def _rates(facts, rates):
    """Only the rates for this kind of agreement."""
    names = {"lease": ["lease"], "loan": ["loan_without_security", "loan_secured_by_title_deeds"]}
    keys = names.get(facts["agreement_type"], ["employment_and_services"])
    lines = [(f"{k.replace('_', ' ').capitalize()}: " if len(keys) > 1 else "") + rates[k] for k in keys]
    return "\n".join([f"{facts['state']}, for a first check only.", *lines, f"How checked: {rates['source_check']}"])
