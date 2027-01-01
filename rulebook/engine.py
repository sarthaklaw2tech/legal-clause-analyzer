"""Checks clause text against the legal rules in rules.json.

    check_clause("Invoices shall be paid within 120 days.", {"supplier_size": "small"})
    check_contract(["clause one ...", "clause two ..."], {"consumer": True})

The law lives in rules.json, not here. This file only decides whether a rule
applies to the parties, whether the clause matches, and how to word the result.
It is a first screen for a lawyer to review, not legal advice.
"""
import json
import re
from pathlib import Path

RULES_PATH = Path(__file__).with_name("rules.json")

AREAS = {"validity", "money_tax", "data_ip", "liability_competition", "disputes"}

# Most serious first. "not_covered" means no rule looked at the clause. It is not a pass.
STATUSES = ["non_compliant", "needs_review", "no_issue_found", "not_covered"]
VERDICTS = set(STATUSES[:3])

# What a caller may say about the contract. A missing fact is "unknown", never "no".
FACTS = {
    "supplier_size": {"micro", "small", "medium", "large"},
    "consumer": {True, False},
    "foreign_party": {True, False},
}

REQUIRED = {"id", "area", "act", "section", "source_url", "verified_on",
            "match", "verdict", "finding", "reason"}
OPTIONAL = {"applies_when", "assumptions"}
MATCH_KEYS = {"all_of", "none_of", "duration"}

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = {w: n * 10 for n, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_WORD_VALUE = {**{w: n for n, w in enumerate(_ONES)}, **_TENS}
_NUMBER_WORD = "(?:" + "|".join([*_WORD_VALUE, "hundred"]) + ")"
_NUMBER = (r"(?:(?P<digits>\d+)(?:st|nd|rd|th)?(?:\s*\([a-z\s-]+\))?|(?P<words>" + _NUMBER_WORD +
           r"(?:[\s-]+(?:and\s+)?" + _NUMBER_WORD + r")*)(?:\s*\(\s*\d+\s*\))?)")
# Months are counted as 30 days and years as 365.
_UNIT_DAYS = {"day": 1, "week": 7, "fortnight": 14, "month": 30, "year": 365}
_DURATION = _NUMBER + (r"\s*\)?[\s-]*(?:(?:calendar|working|business|clear|consecutive)\s+)?"
                       r"(?P<unit>day|week|fortnight|month|year)s?\b")


def _words_to_int(words):
    total = 0
    for word in re.findall(r"[a-z]+", words):
        if word == "hundred":
            total = max(total, 1) * 100
        elif word != "and":
            total += _WORD_VALUE[word]
    return total


def _durations(text, before):
    """Days for every duration in text that directly follows the `before` pattern."""
    for m in re.finditer("(?:" + before + r")\s*" + _DURATION, text):
        number = int(m["digits"]) if m["digits"] else _words_to_int(m["words"])
        yield number * _UNIT_DAYS[m["unit"]], m.group(0)


def _normalise(text):
    text = text.translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"',
                           0x2010: "-", 0x2011: "-", 0x2013: "-", 0x2014: "-"})
    return re.sub(r"\s+", " ", text).strip().lower()


def validate_rules(rules):
    """Raise ValueError on a malformed rule, so a bad rulebook cannot pass silently."""
    seen = set()
    for rule in rules:
        name = rule.get("id", "<no id>")

        def bad(problem):
            raise ValueError(f"Rule {name}: {problem}")

        if REQUIRED - rule.keys():
            bad(f"missing {sorted(REQUIRED - rule.keys())}")
        if rule.keys() - REQUIRED - OPTIONAL:
            bad(f"unknown keys {sorted(rule.keys() - REQUIRED - OPTIONAL)}")
        if name in seen:
            bad("duplicate id")
        seen.add(name)
        if rule["area"] not in AREAS:
            bad(f"unknown area {rule['area']!r}")
        if rule["verdict"] not in VERDICTS:
            bad(f"unknown verdict {rule['verdict']!r}")
        for fact, allowed in rule.get("applies_when", {}).items():
            if fact not in FACTS or not allowed or not set(allowed) <= FACTS[fact]:
                bad(f"bad applies_when {fact!r}")
        match = rule["match"]
        if match.keys() - MATCH_KEYS or not (match.get("all_of") or match.get("duration")):
            bad("match needs all_of or duration, and may also have none_of")
        patterns = match.get("all_of", []) + match.get("none_of", [])
        if "duration" in match:
            duration = match["duration"]
            if duration.keys() - {"before", "more_than_days", "at_most_days"} or \
                    len(duration.keys() & {"more_than_days", "at_most_days"}) != 1 or \
                    "before" not in duration:
                bad("duration needs before and one of more_than_days, at_most_days")
            patterns.append(duration["before"])
        for pattern in patterns:
            try:
                re.compile(pattern)
            except re.error as error:
                bad(f"bad pattern {pattern!r}: {error}")
    return rules


def load_rules(path=RULES_PATH):
    with open(path, encoding="utf-8") as f:
        return validate_rules(json.load(f))


def _matched_text(match, text):
    """The words that triggered the rule, or None if it does not match."""
    if any(re.search(p, text) for p in match.get("none_of", [])):
        return None
    hits = [re.search(p, text) for p in match.get("all_of", [])]
    if not all(hits):
        return None
    evidence = [h.group(0) for h in hits]
    if "duration" in match:
        rule = match["duration"]
        found = list(_durations(text, rule["before"]))
        if "more_than_days" in rule:
            over = [words for days, words in found if days > rule["more_than_days"]]
        else:  # every period in the clause must be within the limit
            within = all(days <= rule["at_most_days"] for days, _ in found)
            over = [words for _, words in found] if within else []
        if not over:
            return None
        evidence = over
    return evidence


def _check_facts(facts):
    facts = {k: v for k, v in (facts or {}).items() if v is not None}
    for fact, value in facts.items():
        if fact not in FACTS:
            raise ValueError(f"Unknown fact {fact!r}. Use one of {sorted(FACTS)}")
        if value not in FACTS[fact]:
            raise ValueError(f"{fact} must be one of {sorted(FACTS[fact], key=str)}, not {value!r}")
    return facts


def check_clause(text, facts=None, rules=None):
    """Return {"status", "findings"} for one clause."""
    facts = _check_facts(facts)
    clause = _normalise(text)
    findings = []
    for rule in load_rules() if rules is None else rules:
        needed = rule.get("applies_when", {})
        if any(f in facts and facts[f] not in allowed for f, allowed in needed.items()):
            continue
        evidence = _matched_text(rule["match"], clause)
        if evidence is None:
            continue
        unknown = [f for f in needed if f not in facts]
        verdict = rule["verdict"]
        if unknown and verdict == "non_compliant":
            verdict = "needs_review"
        findings.append({
            "rule_id": rule["id"],
            "area": rule["area"],
            "act": rule["act"],
            "section": rule["section"],
            "verdict": verdict,
            "finding": rule["finding"],
            "reason": rule["reason"],
            "depends_on": {f: needed[f] for f in unknown},
            "evidence": evidence,
            "assumptions": rule.get("assumptions", []),
            "source_url": rule["source_url"],
        })
    findings.sort(key=lambda f: STATUSES.index(f["verdict"]))
    return {"status": findings[0]["verdict"] if findings else "not_covered", "findings": findings}


def check_contract(clauses, facts=None):
    """Check a plain list of clause texts. Returns one result per clause, in order."""
    if isinstance(clauses, str):
        raise TypeError("Pass a list of clause texts. For one clause use check_clause.")
    rules = load_rules()
    return [{"clause": c, **check_clause(c, facts, rules)} for c in clauses]
