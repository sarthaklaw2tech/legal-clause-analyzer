"""Split lines of a contract into numbered clauses.

Anything that looks like a number may only be a reference ("... under clause
7.2 above"), an amount or a date. So a number starts a clause only if it is the
one that should come next. Where that is a judgement, the clause carries a note
in `guesses`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace

from .model import MAIN, PARTIES, RECITALS, Clause, Contract, Line
from .numbers import from_letters, from_roman

MAX_GAP = 5            # guess: how many missing numbers still count as the same list
MAX_PARTIES = 6
MAX_HEADING_WORDS = 12 # guess: a longer line is a sentence, not a heading

_KEYWORD = re.compile(r"^(clause|article|section|para(?:graph)?)\s+([0-9]{1,3}|[IVXLC]+)\b\s*([.:)]|[-–—]+)?\s*", re.I)
_DECIMAL = re.compile(r"^(\()?([0-9]{1,3}(?:\.[0-9]{1,2}){0,4})([A-Z])?([.)]{1,2})?(?=[\s(A-Za-z]|$)\s*[-–—:]?\s*")
_LETTER = re.compile(r"^(\()?([A-Za-z]{1,6})([.)]{1,2})(?=\s|\(|$)\s*")
_ATTACHED = re.compile(r"^([0-9]{1,3}(?:\.[0-9]{1,2}){0,4})\s?(?=\([A-Za-z0-9]{1,5}\))")
_REFERENCE_END = re.compile(
    r"(?:\b(?:clauses?|sub-?clauses?|articles?|sections?|paragraphs?|para|rules?|regulations?|schedules?|"
    r"annexures?|items?|nos?\.?|rs\.?|inr|under|of|in|to|and|or|by|with|the|at|from|per|than|until|dated|"
    r"both|between|sub-section)|[₹,(&/])$", re.I)
_SENTENCE_END = re.compile(r"(?:[.;:?!]|[-–—]|[.;:,]\s*(?:and|or))[\"'”’)]*$", re.I)
_LEAD_IN = re.compile(r"\bas follows\W*$", re.I)  # "The parties agree as follows:" is no heading
_MONTH = re.compile(r"^(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b", re.I)
_SMALL = set("a an and as at by for from in into of on or per the to upon with under vis-à-vis &".split())
_ABBREVIATION = re.compile(r"^(?:mr|mrs|ms|dr|m/s|rs|no|nos|smt|shri|sri|kum|adv|hon|messrs|inr|i\.e|e\.g|viz)$", re.I)
_RUN_IN = re.compile(r"^(.{2,90}?)\s*(\.\s*[-–—]+|:\s*[-–—]*|[-–—]{1,2}|\.)(?:\s+|(?<=[-–—])(?=\S))(?=\S)")

_WHEREAS = re.compile(r"^(?:and\s+)?whereas\b", re.I)
_RECITAL_TITLE = re.compile(r"^(?:recitals?|background|preamble)\s*[:.]?$", re.I)
_NOW = re.compile(r"^(?:now[,\s]|it is (?:hereby )?(?:mutually )?agreed\b|(?:this|the) \w+ (?:now )?witness)", re.I)
_NOW_INSIDE = re.compile(r"(?<=[.;:,]\s)now[,\s]+(?:it is|this|these|therefore)\b", re.I)
_NOW_FULL = re.compile(r"witness|therefore|hereby agree|agreed", re.I)
_CLOSING = re.compile(r"^(?:in\s+witness\s+(?:whereof|thereof)|signed[,\s]+sealed|signed and delivered)", re.I)
_CONTENTS = re.compile(r"^(?:table of contents|contents|index)\s*:?$", re.I)
_LEADER = re.compile(r"(?:\.\s?){4,}\s*\d{1,3}$|…+\s*\d{1,3}$")
_ORDINAL = "first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth"
_SCHEDULE = re.compile(
    rf"^(?:the\s+)?(?:(?:{_ORDINAL})\s+)?(?:schedule|annexure|annex|appendix|exhibit)"
    r"(?:\s*[-–—]?\s*[\"'“‘]?(?:[0-9]{1,2}|[IVX]+|[A-Z])[\"'”’]?)?"
    r"(?:\s*[-–—:(.]\s*.*|\s+(?:of|above|hereinabove|referred)\b.*)?$", re.I)


@dataclass
class _Mark:
    """One possible reading of the number at the start of a line."""
    kind: str       # "decimal", "(decimal)", "(a)alpha", "(a)roman" and so on
    value: tuple    # (7, 2) for 7.2, (3,) for (c)
    printed: str
    suffix: str = ""


@dataclass
class _Entry:
    mark: _Mark
    clause: Clause
    position: int


def split_lines(lines: list[Line]) -> Contract:
    return _Splitter(lines).run()


class _Splitter:
    def __init__(self, lines):
        self.contract = Contract(source="")
        self.lines = self._without_contents_list(lines)
        self.part = MAIN
        self.in_closing = False
        self.stack: list[_Entry] = []
        self.current: Clause | None = None
        self.preamble: list[str] = []
        self.closing: list[str] = []
        self.group = ""        # heading printed above the next numbered clause
        self.open_heading = False  # the last line was a number or a heading that may go on
        self.previous = ""

    # ---- main loop -------------------------------------------------------

    def run(self):
        contract = self.contract
        if self.lines:
            first = self.lines[0]
            if not first.auto_label and not _marks(first.text):
                contract.title = first.text
                self.lines = self.lines[1:]
        self.split_now = self._split_now_from_recital()
        self.previous = contract.title
        for i, line in enumerate(self.lines):
            if not self._special(line, i):
                self._ordinary(line, i)
            self.previous = line.text
        self._flush_group()
        if not any(c.part == MAIN and c.number for c in contract.clauses):
            self._split_without_numbers()
        contract.preamble = "\n".join(self.preamble)
        contract.closing = "\n".join(self.closing)
        for n in sorted({g for c in contract.clauses for g in c.guesses if g.startswith("Number jumps")}):
            contract.warnings.append(n)
        if not contract.clauses:
            contract.warnings.append("No clauses were found.")
        return contract

    def _split_now_from_recital(self):
        """Give "Now it is hereby agreed" its own line if it ends the last recital. Returns its place, or -1."""
        recitals = False
        for i, line in enumerate(self.lines):
            text = line.text
            recitals = recitals or bool(_RECITAL_TITLE.match(text) or _WHEREAS.match(text))
            if not recitals:
                continue
            if _NOW.match(text) and _NOW_FULL.search(text + " " + self._next_text(i)):
                break
            now = _NOW_INSIDE.search(text)
            if now and _NOW_FULL.search(text[now.start():] + " " + self._next_text(i)):
                before, after = text[:now.start()].rstrip(), text[now.start():]
                self.lines[i:i + 1] = [replace(line, text=before, bold_chars=min(line.bold_chars, len(before))),
                                       replace(line, text=after, bold_chars=0, auto_label="", new_paragraph=True)]
                return i + 1
        return -1

    def _without_contents_list(self, lines):
        kept, inside = [], False
        for line in lines:
            if _CONTENTS.match(line.text):
                inside = True
            elif _LEADER.search(line.text):
                pass
            elif inside and re.search(r"\s\d{1,3}$", line.text) and len(line.text.split()) <= 14:
                pass
            else:
                inside = False
                kept.append(line)
                continue
            self.contract.removed.append(f"contents list: {line.text}")
        return kept

    def _special(self, line, i):
        """Lines that start another part of the document."""
        text = line.text
        starts = self._is_start(line)
        # Guess: up to MAX_PARTIES numbers before "WHEREAS" are the parties, not clauses.
        main = [c for c in self.contract.clauses if c.part == MAIN]
        main_begun = len(main) > MAX_PARTIES or any(c.level > 1 for c in main)

        if ((starts or self.in_closing) and _SCHEDULE.match(text) and len(text.split()) <= 16 and not text.endswith((";", ","))
                and (self.contract.clauses or self.in_closing)
                and (_is_upper(text) or line.heading_style or line.bold_chars >= len(text)
                     or (len(text.split()) <= 4 and not text.endswith(".") and line.new_paragraph))):
            self._flush_group()
            self.part, self.in_closing, self.stack = text, False, []
            self._add(_Mark("", (), ""), "", text, "", line, parent=None)
            return True
        if self.in_closing:
            self.closing.append(text)
            return True
        if (starts or text.startswith("IN WITNESS")) and _CLOSING.match(text) and (self.contract.clauses or i >= 2):
            self._flush_group()
            self.in_closing, self.stack, self.current = True, [], None
            self.closing.append(text)
            return True
        if main_begun or self.part not in (MAIN, RECITALS):
            return False

        if starts and (_RECITAL_TITLE.match(text) or _WHEREAS.match(text)):
            self._flush_group()
            self._enter_recitals()
            if _RECITAL_TITLE.match(text) or re.fullmatch(r"(?:and\s+)?whereas\s*[:,\-–—]*", text, re.I):
                self.preamble.append(text)
                self.current = None
            else:
                self.stack = []
                self._add(_Mark("", (), ""), "", "", text, line, parent=None)
            return True
        if starts and _NOW.match(text) and _NOW_FULL.search(text + " " + self._next_text(i)):
            self._flush_group()
            if self.part == MAIN:
                self._enter_recitals()
            self.part, self.current = MAIN, None
            following = (_marks(f"{l.auto_label} {l.text}".strip()) for l in self.lines[i + 1:])
            first = next((m for m in following if m), [])
            if i != self.split_now or not first or any(m.kind == "decimal" and m.value == (1,) for m, _ in first):
                self.stack = []  # Otherwise the recitals' numbers go on: 3, 3(i), 4.
            self.preamble.append(text)
            return True
        return False

    def _enter_recitals(self):
        self._numbers_so_far_are_parties()
        self.part, self.stack, self.current = RECITALS, [], None

    def _numbers_so_far_are_parties(self):
        for c in self.contract.clauses:
            if c.part == MAIN:
                c.part = PARTIES
                c.text, c.heading = " ".join(x for x in (c.heading, c.text) if x), ""
                c.guesses = []

    def _next_text(self, i):
        return self.lines[i + 1].text if i + 1 < len(self.lines) else ""

    def _ordinary(self, line, i):
        text, auto = line.text, line.auto_label
        taken, bold = self._take_number(line, text, auto, i)
        if taken is not None:
            # "1. (a) The Licensee ..." opens two clauses on one line.
            while (m := _marks(taken)) and m[0][1] is not None and self._opens_child(m):
                inner, bold2 = self._take_number(line, taken, "", i, inner=True)
                if inner is None:
                    break
                taken, bold = inner, bold2
            self._set_content(taken, bold, line)
            return

        if self.open_heading and self.current is not None:
            self.open_heading = False
            c = self.current
            if not c.heading and not c.text and self._own_line_heading(text, line.bold_chars, line):
                c.heading = _clean_heading(text)
                return
            if c.heading and not c.text and not line.new_paragraph and _is_upper(c.heading) and _is_upper(text):
                c.heading += " " + text
                return
        if not _LEAD_IN.search(text) and self._looks_like_group_heading(line, i):
            self._flush_group()
            self.group = text
            return
        self._flush_group()
        self._append(text, line)

    # ---- numbers ---------------------------------------------------------

    def _is_start(self, line):
        """Can a clause start here, or is this the middle of a wrapped sentence?"""
        return (line.new_paragraph or not self.previous
                or bool(_SENTENCE_END.search(self.previous)) or self._previous_was_heading())

    def _previous_was_heading(self):
        return bool(self.group) or self.open_heading or _is_upper(self.previous)

    def _opens_child(self, marks):
        return any(m.value[-1] == 1 and m.kind != "decimal" for m, _ in marks)

    def _take_number(self, line, text, auto, i, inner=False):
        """Returns (rest of the line, bold characters in it), or (None, 0)."""
        whole = f"{auto} {text}" if auto else text
        attached = None if auto else _ATTACHED.match(text)
        if attached:  # "5.1(b) ..." repeats the number of the clause it belongs to
            value = tuple(map(int, attached[1].split(".")))
            at = next((n for n, e in enumerate(self.stack)
                       if e.mark.kind == "decimal" and e.mark.value == value), None)
            if at is not None:
                saved, self.stack = self.stack, self.stack[:at + 2]
                rest = text[attached.end():]
                result = self._take_number(line, rest, "", i, inner=True)
                if result[0] is not None:
                    return result
                self.stack = saved

        options = _marks(whole)
        if not options:
            return None, 0
        if not auto and not inner and not self._plausible(line, options):
            return None, 0
        if (self.part == RECITALS and not inner and options[0][0].kind == "decimal" and options[0][0].value == (1,)
                and any(c.part == RECITALS for c in self.contract.clauses)):
            # Recitals A, B, C and then clause 1, with no "NOW THEREFORE" line between them.
            self.part, self.stack, self.current = MAIN, [], None
        if (self.part == MAIN and not inner and options[0][0].kind == "decimal" and options[0][0].value == (1,)
                and len(self.stack) == 1 and self.stack[0].mark.kind.startswith("(")):
            # (1) Mr A, (2) Ms B, and then clause 1.
            self._numbers_so_far_are_parties()
            self.stack, self.current = [], None
        options = self._settle_roman(options, i)
        choice = self._place(options, trusted=bool(auto), started=inner or self._is_start(line))
        if choice is None:
            return None, 0
        mark, rest, keep, guess = choice
        self.stack = self.stack[:keep]
        parent = self.stack[-1] if self.stack else None
        if mark.kind == "decimal" and (len(mark.value) > 1 or parent is None):
            number = mark.printed.rstrip(".")
        elif parent is None:
            number = mark.printed
        else:
            own = mark.printed if mark.printed.startswith("(") else f"({mark.printed.rstrip('.)')})"
            number = parent.clause.number + own
        clause = self._add(mark, number, "", "", line, parent)
        if guess:
            clause.guesses.append(guess)
        if self.group:
            clause.heading = _clean_heading(self.group)
            clause.guesses.append("Heading taken from the line above the number.")
            self.group = ""
        gone = len(whole) - len(rest) - (len(auto) + 1 if auto else 0)
        return rest, max(0, line.bold_chars - max(0, gone) - (len(line.text) - len(text)))

    def _plausible(self, line, options):
        mark, rest = options[0]
        if _REFERENCE_END.search(self.previous) and not line.new_paragraph and not _is_upper(self.previous) and not _SENTENCE_END.search(self.previous):
            return False
        if not self._is_start(line) and (not rest or rest[0].islower() or mark.value[-1] == 1):
            return False
        if mark.kind == "decimal" and not re.search(r"[.)]$|^(?:cl|ar|se|pa)", mark.printed, re.I):
            # A number without a full stop: "4 TERM" is a clause; "30 days" and "15 March" are not.
            if _MONTH.match(rest) or (len(mark.value) == 1 and not self._own_line_heading(rest, 0, line)):
                return False
        if mark.printed.lower().startswith(("cl", "ar", "se", "pa")):
            # "Section 27 of the Act" is a reference.
            if rest and rest[0].islower():
                return False
        return True

    def _settle_roman(self, options, i):
        """(i) after (h) may be the letter i or the Roman 1. The next number decides."""
        kinds = {m.kind[-5:] for m, _ in options}
        if not {"alpha", "roman"} <= kinds:
            return options
        alpha = next(o for o in options if o[0].kind.endswith("alpha"))
        roman = next(o for o in options if o[0].kind.endswith("roman"))
        base = alpha[0].kind[:-5]
        for line in self.lines[i + 1:i + 60]:
            for m, _ in _marks(f"{line.auto_label} {line.text}".strip()):
                if m.kind == base + "roman" and m.value[0] == roman[0].value[0] + 1:
                    return [roman]
                if m.kind == base + "alpha" and m.value[0] == alpha[0].value[0] + 1:
                    return [alpha]
                if m.kind == "decimal":
                    break
            else:
                continue
            break
        # Nothing follows. A letter needs its neighbour before it, so prefer that.
        if any(e.mark.kind == alpha[0].kind and e.mark.value[0] + 1 == alpha[0].value[0] for e in self.stack):
            return [alpha, roman]
        return [roman, alpha]

    def _place(self, options, trusted, started):
        """Find where a number fits: (mark, rest, how much of the stack to keep, note)."""
        for mark, rest in options:                       # the next one in a list
            for n in range(len(self.stack) - 1, -1, -1):
                if _follows(self.stack[n].mark, mark) == 1:
                    return mark, rest, n, ""
        for mark, rest in options:                       # the first one in a new list
            if mark.value[-1] != 1 or mark.suffix:
                continue
            if len(mark.value) == 1:
                last = len(self.stack) - 1
                if self.stack and self.stack[last].mark.kind == mark.kind != "decimal":
                    return mark, rest, last, "The list restarts here, so this number appears twice."
                return mark, rest, len(self.stack), ""
            for n in range(len(self.stack) - 1, -1, -1):
                if self.stack[n].mark.kind == "decimal" and self.stack[n].mark.value == mark.value[:-1]:
                    return mark, rest, n + 1, ""
            above = _Mark("decimal", mark.value[:-1], "")
            fits = not self.stack or any(_follows(e.mark, above) == 1
                                         or (len(e.mark.value) == len(mark.value)
                                             and e.mark.value[:-2] == mark.value[:-2]
                                             and e.mark.value[-2] + 1 == mark.value[-2])
                                         for e in self.stack if e.mark.kind == "decimal")
            if fits:
                keep = next((n for n, e in enumerate(self.stack) if e.mark.kind == "decimal"), 0)
                return mark, rest, keep, ""
        if not started:
            return None
        for mark, rest in options:                       # some numbers are missing
            for n in range(len(self.stack) - 1, -1, -1):
                step = _follows(self.stack[n].mark, mark)
                if 1 < step <= MAX_GAP and (trusted or not rest or not rest[0].islower()):
                    before = self.stack[n].clause.number
                    return mark, rest, n, f"Number jumps from {before} to {mark.printed.rstrip('.')}. Check whether a clause is missing."
        if trusted:
            mark, rest = options[0]
            keep = next((n for n, e in enumerate(self.stack) if e.mark.kind == mark.kind
                         and len(e.mark.value) == len(mark.value)), len(self.stack))
            return mark, rest, keep, f"Number {mark.printed} is out of order."
        return None

    def _add(self, mark, number, heading, text, line, parent):
        clause = Clause(number=number, heading=heading, text=text, level=len(self.stack) + 1, part=self.part,
                        parent=parent.position if parent else None, page=line.page, label=mark.printed)
        self.contract.clauses.append(clause)
        self.stack.append(_Entry(mark, clause, len(self.contract.clauses) - 1))
        if not mark.kind:
            self.stack.pop()  # an unnumbered block has no sub-clauses
        self.current = clause
        self.open_heading = True
        return clause

    # ---- headings and text -----------------------------------------------

    def _set_content(self, rest, bold, line):
        c = self.current
        if not rest:
            return
        if self._own_line_heading(rest, bold, line):
            # "PART B - PAYMENT" above "4. Fees": keep both, so no words are lost.
            own = _clean_heading(rest)
            c.heading = f"{c.heading} / {own}" if c.heading else own
            return
        self.open_heading = False
        heading, text = _run_in_heading(rest, bold)
        if heading:
            c.heading = f"{c.heading} / {heading}" if c.heading else heading
        c.text = text

    def _own_line_heading(self, text, bold, line):
        words = text.split()
        if not words or len(words) > MAX_HEADING_WORDS or ";" in text or text[-1] == "," or not text[0].isalpha():
            return False
        if _ABBREVIATION.match(words[0].rstrip(".")):
            return False
        if text[-1] == "." and not (line.heading_style or _is_upper(text) or bold >= len(text)):
            return False
        return (line.heading_style or bold >= len(text) or _is_upper(text)
                or (_is_title(text) and len(words) <= 9))

    def _looks_like_group_heading(self, line, i):
        """A title alone on a line, just before a numbered clause."""
        text = line.text
        if text.strip(" :,-").lower() in ("and", "between", "by and between", "or", "whereas"):
            return False
        if not (self._own_line_heading(text, line.bold_chars, line)
                and (line.heading_style or _is_upper(text) or line.bold_chars >= len(text))):
            return False
        after = self.lines[i + 1] if i + 1 < len(self.lines) else None
        if after is None or not self._is_start(line):
            return False
        decimals = [m for m, _ in _marks(f"{after.auto_label} {after.text}".strip()) if m.kind == "decimal"]
        tops = [e.mark for e in self.stack if e.mark.kind == "decimal"][:1]
        return any((len(m.value) == 1 or m.value[-1] == 1)
                   and (not tops or tops[0].value[0] + 1 == m.value[0]) for m in decimals)

    def _flush_group(self):
        if self.group:
            group, self.group = self.group, ""
            self._append(group, None)

    def _append(self, text, line):
        self.open_heading = False
        if self.current is None:
            if self.preamble and line is not None and not line.new_paragraph:
                self.preamble[-1] += " " + text
            else:
                self.preamble.append(text)
        elif not self.current.text:
            self.current.text = text
        elif line is not None and not line.new_paragraph:
            glue = "" if re.search(r"\w-$", self.current.text) else " "
            self.current.text += glue + text
        else:
            self.current.text += "\n" + text

    # ---- contracts without numbers ---------------------------------------

    def _split_without_numbers(self):
        """Use headings if there are any, otherwise one clause per paragraph."""
        contract = self.contract
        note = "The contract has no clause numbers, so this split is a guess."
        body, before, mode = [], [], "before"
        has_now = any(_NOW.match(l.text) and _NOW_FULL.search(l.text) for l in self.lines)
        for i, line in enumerate(self.lines):
            heading = self._own_line_heading(line.text, line.bold_chars, line) and (
                line.heading_style or _is_upper(line.text) or line.bold_chars >= len(line.text))
            if mode == "before":
                before.append(line)
                if has_now and _NOW.match(line.text) and _NOW_FULL.search(line.text):
                    mode = "body"
                elif not has_now and heading and not _RECITAL_TITLE.match(line.text):
                    mode = "body"
                    body.append((before.pop(), True))
                continue
            if _CLOSING.match(line.text) or (_SCHEDULE.match(line.text) and heading):
                break
            body.append((line, heading))
        if not body:
            return
        others = [c for c in contract.clauses if c.part != MAIN]
        in_body = {id(l) for l, _ in body}
        text_in_body = {l.text for l, _ in body}
        self.preamble = [p for p in self.preamble if p not in text_in_body]
        made, use_headings = [], any(h for _, h in body)
        for line, heading in body:
            if heading:
                made.append(Clause("", _clean_heading(line.text), "", 1, page=line.page, guesses=[note]))
            elif made and (use_headings or not line.new_paragraph):
                glue = " " if not line.new_paragraph else "\n"
                made[-1].text = (made[-1].text + glue + line.text).strip()
            else:
                made.append(Clause("", "", line.text, 1, page=line.page, guesses=[note]))
        early = [c for c in others if c.part in (PARTIES, RECITALS)]
        contract.clauses = early + made + [c for c in others if c not in early]
        contract.warnings.append(
            "No clause numbers were found. The contract was split at its "
            + ("headings." if use_headings else "paragraphs."))


def _follows(before: _Mark, after: _Mark) -> int:
    """How many steps `after` is past `before` in the same list. 0 if it isn't."""
    if before.kind != after.kind or len(before.value) != len(after.value):
        return 0
    if before.value[:-1] != after.value[:-1]:
        return 0
    step = after.value[-1] - before.value[-1]
    if step == 0 and after.suffix > before.suffix:  # 5, then 5A inserted later
        return 1
    return max(step, 0)


def _marks(text) -> list[tuple[_Mark, str]]:
    """Every way to read the start of the text as a clause number."""
    m = _KEYWORD.match(text)
    if m:
        value = int(m[2]) if m[2].isdigit() else from_roman(m[2])
        rest = text[m.end():]
        if value and (m[3] or not rest or rest[0].isupper()):
            return [(_Mark("decimal", (value,), f"{m[1]} {m[2]}"), rest)]
        return []
    m = _DECIMAL.match(text)
    if m:
        opening, digits, suffix, closing = m[1], m[2], m[3] or "", m[4] or ""
        if opening and ")" not in closing:
            return []
        if suffix and not closing and len(digits) < 3 and "." not in digits and not text[m.end():]:
            return []
        value = tuple(map(int, digits.split(".")))
        if len(value) == 2 and value[1] == 0:  # "1.0 DEFINITIONS"
            value = value[:1]
        if 0 in value:
            return []
        kind = "(decimal)" if opening else "decimal)" if ")" in closing and len(value) == 1 else "decimal"
        printed = f"({digits}{suffix})" if opening else digits + suffix + (")" if kind == "decimal)" else "")
        mark = _Mark(kind, value, printed if kind != "decimal" or not closing else printed + ".", suffix)
        return [(mark, text[m.end():])]
    m = _LETTER.match(text)
    if m:
        opening, letters, closing = m[1], m[2], m[3]
        if opening and ")" not in closing:
            return []
        if not (letters.islower() or letters.isupper()):
            return []
        shape = "(" if opening else ""
        shape += ("a" if letters.islower() else "A") + (")" if ")" in closing else ".")
        printed = f"({letters})" if opening else letters + (")" if ")" in closing else "")
        out = []
        for name, value in (("roman", from_roman(letters)), ("alpha", from_letters(letters))):
            if value:
                out.append((_Mark(shape + name, (value,), printed), text[m.end():]))
        return out
    return []


def _is_upper(text):
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 3 and all(c.isupper() for c in letters)


def _is_title(text):
    words = [w.strip("\"'“”‘’(),") for w in re.split(r"[\s/]+", text)]
    words = [w for w in words if w]
    return (bool(words) and words[0][0].isupper()
            and all(w.lower() in _SMALL or not w[0].isalpha() or w[0].isupper() for w in words))


def _clean_heading(text):
    return re.sub(r"\s*(?:[.:]\s*[-–—]*|[-–—]+)\s*$", "", text).strip()


def _run_in_heading(text, bold):
    """Split 'Term. This Agreement ...' into its heading and its text."""
    lead = text[:bold].strip()
    if lead and bold < len(text) and 1 <= len(lead.split()) <= MAX_HEADING_WORDS and lead[0].isupper():
        rest = text[bold:].strip()
        # Bold defined terms and party names also start sentences. A heading is set off by a stop.
        if re.search(r"[.:–—-]$", lead) or re.match(r"[.:–—-]", rest):
            return _clean_heading(lead), re.sub(r"^[.:–—-]+\s*", "", rest)
    m = _RUN_IN.match(text)
    if m:
        title, rest = m[1], text[m.end():]
        words = title.split()
        if (len(words) <= 8 and not _ABBREVIATION.match(words[-1]) and (_is_title(title) or _is_upper(title))
                and title[0].isalpha() and (rest[0].isupper() or rest[0] in "\"“‘'(")):
            return _clean_heading(title), rest
    return "", text
