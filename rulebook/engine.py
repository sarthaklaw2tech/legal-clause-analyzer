"""Checks clause text against the legal rules in the rules folder.

    check_clause("Invoices shall be paid within 120 days.", {"supplier_size": "small"})
    check_contract(["clause one ...", "clause two ..."], {"consumer": True})
    check_whole_contract(["clause one ...", ...], {"agreement_type": "lease", "state": "Delhi"})

The law lives in rules/*.json, not here. This file only decides whether a rule
applies to the parties, whether the wording matches, and how to report it.
It is a first screen for a lawyer to review, not legal advice.
"""
import datetime
import itertools
import json
import re
from functools import lru_cache
from pathlib import Path

# Python keeps only 512 compiled patterns. The rules have more, so keep them all here.
_compiled = lru_cache(maxsize=None)(re.compile)

RULES_DIR = Path(__file__).with_name("rules")
STAMP_RATES_PATH = Path(__file__).with_name("stamp_rates.json")
WORDS_PATH = Path(__file__).with_name("words.json")
SUGGESTIONS_PATH = Path(__file__).with_name("suggestions.json")

AREAS = {"validity", "money_tax", "data_ip", "liability_competition", "disputes",
         "stamp_duty", "employment", "services", "lease", "loan"}

# Most serious first. "not_covered" means no rule looked at the clause. It is not a pass.
STATUSES = ["non_compliant", "needs_review", "no_issue_found", "not_covered"]
BY_MEANING = "Spotted from the meaning of the words, not from a set pattern, so it is less certain."
VERDICTS = set(STATUSES[:3])
REVIEW_STATES = {"not yet reviewed", "approved"}

STATES = ["Delhi", "Maharashtra", "Karnataka", "Tamil Nadu", "Telangana", "Haryana",
          "Uttar Pradesh", "Gujarat", "West Bengal", "Rajasthan", "Other"]
AGREEMENT_TYPES = ["employment", "services", "lease", "loan", "sale", "supply",
                   "distribution", "licence", "assignment", "software", "nda", "shareholders", "other"]
# A software or technology agreement is also a licence, so the rules for licences apply to it.
ALSO = {"software": "licence"}
# Nobody sells anything in these agreements, so rules that turn on these facts do not apply.
_TRADE = {"supplier_size", "public_sector_buyer", "consumer"}
NO_TRADE = {"nda": _TRADE, "shareholders": _TRADE}
YES_NO = [True, False]

# What a caller may say about the contract. A missing fact is "unknown", never "no".
FACTS = {
    "agreement_type": AGREEMENT_TYPES,
    "state": STATES,                        # where it is signed, or where the property is
    "supplier_size": ["micro", "small", "medium", "large"],
    "consumer": YES_NO,                     # the buyer is a consumer
    "foreign_party": YES_NO,
    "public_sector_buyer": YES_NO,          # a Central public sector enterprise
    "worker": YES_NO,                       # a "worker" under the Labour Codes
    "rbi_regulated_lender": YES_NO,
    "individual_borrower": YES_NO,          # borrowing for non-business use
}

REQUIRED = {"id", "area", "act", "section", "citation", "sources", "source_check", "confirmed",
            "review", "severity", "applies", "looks_for", "law", "checks"}
OPTIONAL = {"applies_when", "never_when", "assumptions", "in_force_from", "in_force_until"}
MATCH_KEYS = {"all_of", "none_of", "duration", "percent"}
CHECK_KEYS = {
    "clause": MATCH_KEYS | {"type", "verdict", "finding", "reason", "section", "within", "unless_clause"},
    "missing": {"type", "when", "absent", "finding"},
    "manual": {"type", "when"},
}

_ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen "
         "fourteen fifteen sixteen seventeen eighteen nineteen").split()
_TENS = {w: n * 10 for n, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_WORD_VALUE = {**{w: n for n, w in enumerate(_ONES)}, **_TENS}
_NUMBER_WORD = "(?:" + "|".join([*_WORD_VALUE, "hundred"]) + ")"
_NUMBER = (r"(?:(?P<digits>\d+)(?:st|nd|rd|th)?(?:\s*\([a-z\s-]+\))?|(?P<words>" + _NUMBER_WORD +
           r"(?:[\s-]+(?:and\s+)?" + _NUMBER_WORD + r")*)(?:\s*\(\s*\d+\s*\))?)")
# Words further apart than this, in characters, are not about the same point. A problem is
# then not raised. Real contracts have sentences of 1,000 characters and more.
# A check can set its own limit with the key `within`.
FAR_APART = 200
# Months are counted as 30 days and years as 365.
_UNIT_DAYS = {"hour": 1 / 24, "day": 1, "week": 7, "fortnight": 14, "month": 30, "year": 365}
_DURATION = _NUMBER + (r"\s*\)?[\s-]*(?:(?:calendar|working|business|clear|consecutive)\s+)?"
                       r"(?P<unit>hour|day|week|fortnight|month|year)s?\b")


_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|per ?cent\b|percent\b)(.{0,20})")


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
    for m in _compiled("(?:" + before + r")\s*" + _DURATION).finditer(text):
        number = int(m["digits"]) if m["digits"] else _words_to_int(m["words"])
        yield number * _UNIT_DAYS[m["unit"]], m.group(0)


def _percentages(text, before):
    """Yearly rate for every percentage in text that directly follows `before`."""
    for m in _compiled("(?:" + before + ")").finditer(text):
        p = _PERCENT.match(text[m.end():].lstrip())
        if p:
            monthly = re.match(r"\s*(?:per|a|each|every|/)\s*month", p[2])
            yield float(p[1]) * (12 if monthly else 1), m.group(0) + " " + p[0].strip()


def _normalise(text):
    text = text.translate({0x2018: "'", 0x2019: "'", 0x201C: '"', 0x201D: '"',
                           0x2010: "-", 0x2011: "-", 0x2013: "-", 0x2014: "-"})
    text = re.sub(r"\s+", " ", text).strip().lower()
    text = re.sub(r"\b([ap])\.? ?m\.(?=\W|$)", r"\1m", text)
    text = re.sub(r"\binr\b\.?", "rs", text)
    # "Mr R. K. Mehta" must not end a sentence at each initial.
    text = re.sub(r"\b(?:mr|mrs|ms|dr|shri|smt)\.?(?: ?[a-z]\.)+", lambda m: m[0].replace(".", " "), text)
    return re.sub(r"\b(rs|no|nos|mr|mrs|ms|dr|ltd|pvt|co|art|inc)\.", r"\1", text)


def _sentences(text):
    """Rules match within one sentence, so unrelated sentences are not read together.

    A list such as "The Agency promises that: (a) ...; (b) ...; (c) ..." is one long
    sentence. Each item is read on its own, after the words that open the list.
    """
    out = []
    for sentence in re.split(r"(?<=\.)\s+", text):
        opening, colon, rest = sentence.partition(":")
        items = re.split(r";(?! ?(?:and |or )?(?:provided|except|but|however|save|unless|otherwise)\b)", rest)
        if len(items) < 3:
            out.append(sentence)
        else:
            out += [f"{opening}{colon} {item.strip()}" for item in items if item.strip()]
    return out


def _check_match(match, bad):
    if not match.keys() & {"all_of", "duration", "percent"}:
        bad("a match needs all_of, duration or percent")
    patterns = match.get("all_of", []) + match.get("none_of", [])
    for key, limits in (("duration", {"more_than_days", "at_most_days"}),
                        ("percent", {"more_than", "less_than"})):
        if key in match:
            if match[key].keys() - limits - {"before"} or "before" not in match[key] \
                    or len(match[key].keys() & limits) != 1:
                bad(f"{key} needs before and one of {sorted(limits)}")
            patterns.append(match[key]["before"])
    _check_patterns(patterns, bad)


def _check_patterns(patterns, bad):
    for pattern in patterns:
        try:
            _compiled(pattern)
        except re.error as error:
            bad(f"bad pattern {pattern!r}: {error}")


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
        if rule["review"] not in REVIEW_STATES:
            bad(f"unknown review state {rule['review']!r}")
        for key in ("in_force_from", "in_force_until"):
            if key in rule:
                datetime.date.fromisoformat(rule[key])
        for key in ("applies_when", "never_when"):
            for fact, values in rule.get(key, {}).items():
                if fact not in FACTS or not values or not set(values) <= set(FACTS[fact]):
                    bad(f"bad {key} {fact!r}")
        if not rule["checks"]:
            bad("needs at least one check")
        for check in rule["checks"]:
            if check.get("type") not in CHECK_KEYS:
                bad(f"unknown check type {check.get('type')!r}")
            if check.keys() - CHECK_KEYS[check["type"]]:
                bad(f"unknown check keys {sorted(check.keys() - CHECK_KEYS[check['type']])}")
            if check["type"] == "clause":
                if check.get("verdict") not in VERDICTS:
                    bad(f"unknown verdict {check.get('verdict')!r}")
                _check_match(check, bad)
                _check_patterns(check.get("unless_clause", []), bad)
                if not isinstance(check.get("within", 1), int) or check.get("within", 1) < 1:
                    bad("within must be a number of characters")
            elif "when" in check:
                _check_match(check["when"], bad)
            if check["type"] == "missing":
                if not check.get("absent"):
                    bad("a missing check needs absent")
                _check_patterns([check["absent"]], bad)
    return rules


def _fill_words(text):
    """Put the shared word lists in place of <<name>>, such as <<pay>> for salary, wages and so on."""
    words = json.loads(WORDS_PATH.read_text(encoding="utf-8"))
    return re.sub(r"<<(\w+)>>", lambda m: json.dumps("(?:" + words[m[1]] + ")", ensure_ascii=False)[1:-1], text)


def load_rules(path=RULES_DIR):
    rules = []
    for file in sorted(Path(path).glob("*.json")):
        rules += json.loads(_fill_words(file.read_text(encoding="utf-8")))
    if not rules:
        raise ValueError(f"No rules found in {path}")
    return validate_rules(rules)


def load_suggestions(path=SUGGESTIONS_PATH):
    """What to change in the contract, in plain words, for each rule id. These are drafts, like the rules."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _limit_hits(found, limit, above, within):
    """Values past a limit, or all values if every one of them is within it."""
    if above in limit:
        return [words for value, words in found if value > limit[above]]
    return [words for _, words in found] if all(v <= limit[within] for v, _ in found) else []


def _width(hits):
    return max(h.end() for h in hits) - min(h.start() for h in hits)


def _nearest(hits):
    """One match for each pattern, chosen so that they stand as close together as possible."""
    if not hits:
        return []
    return min(([min(h, key=lambda m: max(m.end(), a.end()) - min(m.start(), a.start())) for h in hits]
                for a in hits[0]), key=_width)


def _matched_text(match, text):
    """The words that triggered the rule, or None if it does not match."""
    if any(_compiled(p).search(text) for p in match.get("none_of", [])):
        return None
    hits = [list(itertools.islice(_compiled(p).finditer(text), 30)) for p in match.get("all_of", [])]
    if not all(hits):
        return None
    nearest, far_apart = _nearest(hits), match.get("within", FAR_APART)
    if match.get("verdict") != "no_issue_found" and nearest and _width(nearest) > far_apart:
        return None
    evidence = [h.group(0).strip() for h in nearest]
    if "duration" in match:
        limit = match["duration"]
        evidence = _limit_hits(list(_durations(text, limit["before"])), limit,
                               "more_than_days", "at_most_days")
    if "percent" in match:
        limit = match["percent"]
        found = list(_percentages(text, limit["before"]))
        if "less_than" in limit:
            evidence = [words for value, words in found if value < limit["less_than"]]
        else:
            evidence = [words for value, words in found if value > limit["more_than"]]
    if nearest and match.get("verdict") != "no_issue_found" and match.keys() & {"duration", "percent"}:
        start, end = min(h.start() for h in nearest), max(h.end() for h in nearest)
        evidence = [words for words in evidence if any(
            max(end, m.end()) - min(start, m.start()) <= far_apart + len(words)
            for m in re.finditer(re.escape(words), text))]
    return evidence or None


def _first_match(match, sentences):
    for sentence in sentences:
        evidence = _matched_text(match, sentence)
        if evidence:
            return evidence
    return None


def _check_facts(facts):
    facts = {k: v for k, v in (facts or {}).items() if v is not None}
    for fact, value in facts.items():
        if fact not in FACTS:
            raise ValueError(f"Unknown fact {fact!r}. Use one of {sorted(FACTS)}")
        if value not in FACTS[fact]:
            raise ValueError(f"{fact} must be one of {FACTS[fact]}, not {value!r}")
    return facts


def _applies(rule, facts, today):
    """Return (applies, facts still unknown)."""
    needed = rule.get("applies_when", {})
    if any(f in facts and facts[f] not in allowed and ALSO.get(facts[f]) not in allowed for f, allowed in needed.items()):
        return False, []
    if NO_TRADE.get(facts.get("agreement_type"), set()) & needed.keys():
        return False, []
    if any(facts.get(f) in values for f, values in rule.get("never_when", {}).items()):
        return False, []
    if rule.get("in_force_until", "9999-12-31") <= today.isoformat():
        return False, []
    return True, [f for f in needed if f not in facts]


def _finding(rule, verdict, finding, today, unknown=(), evidence=(), check=None):
    check = check or {}
    notes = list(rule.get("assumptions", []))
    starts = rule.get("in_force_from", "")
    if starts > today.isoformat():
        notes.insert(0, f"This duty starts on {starts}.")
    if not rule["confirmed"]:
        notes.insert(0, "UNCONFIRMED: the source was a copy or a commentary, in whole or in part.")
    return {
        "rule_id": rule["id"],
        "area": rule["area"],
        "act": rule["act"],
        "section": check.get("section", rule["section"]),
        "citation": rule["citation"],
        "verdict": verdict,
        "severity": rule["severity"],
        "finding": finding,
        "reason": check.get("reason", rule["law"]),
        "depends_on": {f: rule["applies_when"][f] for f in unknown},
        "evidence": list(evidence),
        "assumptions": notes,
        "review": rule["review"],
        "confirmed": rule["confirmed"],
        "source_check": rule["source_check"],
        "sources": rule["sources"],
    }


# The opening names the parties and a definitions clause explains words.
# They set no terms of their own, so they are never shown as a pass.
_OPENING = re.compile(r"\b(?:agreement|deed|contract|lease|licen[cs]e)\b.{0,80}\b(?:made|entered|executed)\b.{0,600}\bbetween\b"
                      r"|\bhereinafter\b.{0,40}\b(?:called|referred|known|termed)\b|^\W*(?:and )?whereas\b"
                      r"|^[\d.\s]*definitions?\b|\bwords and expressions\b.{0,120}\bmeaning", re.S)


def check_clause(text, facts=None, rules=None, as_of=None, reader=None):
    """Return {"status", "findings"} for one clause.

    as_of is the date to test the law on, as a datetime.date. The default is today.
    reader is a second way to spot problems, for wording that the rules do not know.
    reader(text) returns a list of {"rule_id", "finding", "quote"}. Each one is shown
    as needs_review, and only if that rule applies and found nothing itself. Such a
    finding also has found_by "meaning", and the hit's "suggestion" if it has one.
    """
    facts = _check_facts(facts)
    today = as_of or datetime.date.today()
    rules = load_rules() if rules is None else rules
    whole = _normalise(text)
    sentences = _sentences(whole)
    opening = _OPENING.search(whole)
    findings = []
    for rule in rules:
        applies, unknown = _applies(rule, facts, today)
        if not applies:
            continue
        matched = []
        for check in rule["checks"]:
            if check["type"] != "clause":
                continue
            verdict = check["verdict"]
            if opening and verdict == "no_issue_found":
                continue
            # Too weak to raise when the rule may not even apply to this contract.
            if unknown and (verdict == "needs_review" or not rule["confirmed"] or len(unknown) > 1):
                continue
            if any(_compiled(p).search(whole) for p in check.get("unless_clause", [])):
                continue
            evidence = _first_match(check, sentences)
            if evidence is None:
                continue
            not_settled = (unknown or not rule["confirmed"]
                           or rule.get("in_force_from", "") > today.isoformat())
            if verdict == "non_compliant" and not_settled:
                verdict = "needs_review"
            matched.append(_finding(rule, verdict, check.get("finding", rule["looks_for"]),
                                    today, unknown, evidence, check))
        if matched:  # one finding for each rule, the most serious
            findings.append(min(matched, key=lambda f: STATUSES.index(f["verdict"])))
    if reader:
        findings += _read_by_meaning(reader(text), rules, facts, today, findings)
    findings.sort(key=lambda f: STATUSES.index(f["verdict"]))
    return {"status": findings[0]["verdict"] if findings else "not_covered", "findings": findings}


def _read_by_meaning(hits, rules, facts, today, by_rules):
    """Turn what the second reader spotted into findings, with the law taken from the rule.

    by_rules is what the rules found. A hit is left out if its rule is among them, or if a
    rule under the same section passed the same sentence."""
    by_id = {r["id"]: r for r in rules}
    found = {f["rule_id"] for f in by_rules}
    passed = [(f["act"], f["section"], f["evidence"]) for f in by_rules
              if f["verdict"] == "no_issue_found" and f["evidence"]]
    findings = []
    for hit in hits:
        rule = by_id.get(hit["rule_id"])
        if rule is None or rule["id"] in found:
            continue
        applies, unknown = _applies(rule, facts, today)
        if not applies or unknown:
            continue
        sentence = _normalise(hit["quote"])
        if any((act, section) == (rule["act"], rule["section"]) and all(w in sentence for w in words)
               for act, section, words in passed):
            continue
        finding = _finding(rule, "needs_review", hit["finding"], today, evidence=[hit["quote"]])
        finding["assumptions"].insert(0, BY_MEANING)
        finding["found_by"] = "meaning"
        if hit.get("suggestion"):
            finding["suggestion"] = hit["suggestion"]
        findings.append(finding)
        found.add(rule["id"])
    return findings


def check_contract(clauses, facts=None, as_of=None):
    """Check a plain list of clause texts. Returns one result per clause, in order."""
    _check_list(clauses)
    rules = load_rules()
    return [{"clause": c, **check_clause(c, facts, rules, as_of)} for c in clauses]


def check_whole_contract(clauses, facts=None, as_of=None):
    """Look for what the contract leaves out, which no single clause can show.

    Returns {"missing", "manual", "facts_needed"}:
    missing: findings for terms that no clause contains. All are needs_review.
    manual: rules that apply but that a person must check, because the text cannot show the answer.
    facts_needed: facts that would let more rules run, with the rules waiting for each.
    """
    _check_list(clauses)
    facts = _check_facts(facts)
    today = as_of or datetime.date.today()
    texts = [_normalise(c) for c in clauses]
    sentences = [s for t in texts for s in _sentences(t)]
    missing, manual, facts_needed = [], [], {}
    for rule in load_rules():
        applies, unknown = _applies(rule, facts, today)
        if not applies:
            continue
        for fact in unknown:
            facts_needed.setdefault(fact, []).append(rule["id"])
        if unknown:
            continue
        for check in rule["checks"]:
            if check["type"] == "clause":
                continue
            evidence = _first_match(check["when"], sentences) if "when" in check else []
            if evidence is None:
                continue
            finding = _finding(rule, "needs_review", check.get("finding", rule["looks_for"]),
                               today, evidence=evidence)
            if check["type"] == "manual":
                if rule["id"] == "STD-02":
                    finding["rates"] = _stamp_rates(facts)
                finding["finding"] = "Not tested. Check for this: " + finding["finding"]
                manual.append(finding)
            elif not any(_compiled(check["absent"]).search(t) for t in texts):
                missing.append(finding)
                break
    return {"missing": missing, "manual": manual, "facts_needed": facts_needed}


def _check_list(clauses):
    if isinstance(clauses, str):
        raise TypeError("Pass a list of clause texts. For one clause use check_clause.")


def _stamp_rates(facts):
    rates = json.loads(STAMP_RATES_PATH.read_text(encoding="utf-8"))
    return rates.get(facts["state"])
