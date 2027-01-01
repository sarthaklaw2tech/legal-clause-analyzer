from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

# Values of Clause.part
PARTIES = "parties"
RECITALS = "recitals"
MAIN = "main"
# A schedule or annexure uses its own title as the part, e.g. "ANNEXURE A".


@dataclass
class Line:
    """One line of a PDF, or one paragraph of a Word file, before splitting."""

    text: str
    page: int | None = None
    auto_label: str = ""        # number that Word generates, not present in the text
    bold_chars: int = 0         # where the bold at the start ends; a plain number before it is skipped
    heading_style: bool = False
    new_paragraph: bool = True  # False when this may be a wrapped line


_PLAIN_NUMBER = re.compile(r"(?:clause |article |section )?\(?\w{1,5}(?:\.\d{1,2})*(?:[.)]+|(?<=\d))\s+", re.I)


def bold_end(text: str, bold: list[bool]) -> int:
    """Where the bold lead of a line ends, as in '5.2 **Governing law.** This ...'. 0 if there is none."""
    start = 0
    if bold and not bold[0]:
        m = _PLAIN_NUMBER.match(text)
        if not m:
            return 0
        start = m.end()
    end = start
    for i in range(start, len(text)):
        if text[i].isspace():
            continue
        if not bold[i]:
            break
        end = i + 1
    return end if end > start else 0


@dataclass
class Clause:
    number: str                 # full number, e.g. "7.2(a)"; "" if the contract has none
    heading: str
    text: str                   # this clause only, without its sub-clauses
    level: int                  # 1 = main clause, 2 = sub-clause, ...
    part: str = MAIN
    parent: int | None = None   # position of the parent in Contract.clauses
    page: int | None = None     # PDF only
    label: str = ""             # the number as printed, e.g. "(a)"
    guesses: list[str] = field(default_factory=list)


@dataclass
class Contract:
    source: str
    title: str = ""
    preamble: str = ""          # text before the first clause, other than the title
    closing: str = ""           # "IN WITNESS WHEREOF" and the signatures
    clauses: list[Clause] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)  # page headers, footers, contents list

    def full_text(self, clause: Clause) -> str:
        """The clause with its heading and everything nested under it, in order."""
        start = next(i for i, c in enumerate(self.clauses) if c is clause)
        parts = [" ".join(x for x in (clause.heading, clause.text) if x)]
        for child in self.clauses[start + 1:]:
            if child.level <= clause.level or child.part != clause.part:
                break
            parts.append(" ".join(x for x in (child.label, child.heading, child.text) if x))
        return "\n".join(p for p in parts if p)

    def clause_texts(self, part: str | None = MAIN) -> list[str]:
        """Plain list with one complete text per main clause, for the rules engine.

        Pass part=None to include the parties, recitals and schedules too.
        """
        return [self.full_text(c) for c in self.clauses
                if c.level == 1 and (part is None or c.part == part)]

    def to_dict(self) -> dict:
        return asdict(self)
