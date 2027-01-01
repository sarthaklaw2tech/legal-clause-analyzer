"""Turn a Word file into lines of text, working out Word's automatic numbers.

Word does not store the "7.2" of an automatically numbered paragraph as text.
It stores a list definition and counts when it displays the page, so the same
counting is done here.
"""
from __future__ import annotations

import re

import docx
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph

from .errors import ContractReadError
from .model import Line, bold_end
from .numbers import to_letters, to_roman

ONLY_LABEL = re.compile(r"^\(?[0-9A-Za-z]{1,4}(?:\.[0-9]+)*[.)]?$")


def docx_lines(file, name):
    """file is an open binary file. name is used in messages."""
    try:
        document = docx.Document(file)
    except Exception as e:
        raise ContractReadError(f"{name} is damaged or is not a Word (.docx) file.") from e

    body = document.element.body
    numbering = _Numbering(document)
    lines, removed = [], []
    for block in _blocks(body):
        if block.tag == qn("w:tbl"):
            lines += _table_lines(Table(block, document), numbering)
        else:
            paragraph = Paragraph(block, document)
            found = _paragraph_lines(paragraph, numbering)
            if (paragraph.style is not None and (paragraph.style.name or "").lower().startswith("toc ")):
                removed += [f"contents list: {line.text}" for line in found]
            else:
                lines += found

    warnings = []
    if any(True for _ in body.iter(qn("w:ins"), qn("w:del"), qn("w:moveFrom"))):
        warnings.append("The file has tracked changes. It was read as if all of them were accepted.")
    if any(True for _ in body.iter(qn("w:txbxContent"))):
        warnings.append("The file has text boxes. Their text is not in the clause list.")
    if any(True for _ in body.iter(qn("w:footnoteReference"), qn("w:endnoteReference"))):
        warnings.append("The file has footnotes or endnotes. Their text is not in the clause list.")
    if not lines:
        pictures = any(True for _ in body.iter(qn("w:drawing"), qn("w:pict")))
        raise ContractReadError(
            f"{name} has no text to read."
            + (" It holds only pictures, probably scanned pages. Run them through OCR first." if pictures else ""))
    return lines, warnings, removed


def _blocks(parent):
    """Paragraphs and tables in order, including those inside content controls."""
    for child in parent.iterchildren():
        if child.tag in (qn("w:p"), qn("w:tbl")):
            yield child
        elif child.tag in (qn("w:sdt"), qn("w:sdtContent"), qn("w:ins"), qn("w:moveTo"), qn("w:customXml")):
            yield from _blocks(child)


def _runs(element):
    for child in element.iterchildren():
        if child.tag == qn("w:r"):
            yield child
        elif child.tag not in (qn("w:pPr"), qn("w:del"), qn("w:moveFrom")):
            yield from _runs(child)


def _run_text(run):
    out = ""
    for child in run.iterchildren():
        if child.tag == qn("w:t"):
            out += child.text or ""
        elif child.tag in (qn("w:tab"), qn("w:ptab")):
            out += " "
        elif child.tag in (qn("w:br"), qn("w:cr")):
            out += "\n"
        elif child.tag == qn("w:noBreakHyphen"):
            out += "-"
    return out


def _paragraph_lines(paragraph, numbering):
    label = numbering.label(paragraph)
    style_bold = bool(_style_value(paragraph.style, lambda s: s.font.bold))
    chars = []  # (character, is it bold)
    for run in _runs(paragraph._p):
        flag = run.find(qn("w:rPr") + "/" + qn("w:b"))
        bold = style_bold if flag is None else flag.get(qn("w:val"), "1") not in ("0", "false", "off")
        chars += [(ch, bold) for ch in _run_text(run)]

    name = ((paragraph.style.name if paragraph.style is not None else "") or "").lower()
    lines, start = [], 0
    for end in [i for i, (ch, _) in enumerate(chars) if ch == "\n"] + [len(chars)]:
        piece, start = chars[start:end], end + 1
        text, bold = "", []
        for ch, is_bold in piece:
            if ch.isspace():
                if text and not text.endswith(" "):
                    text += " "
                    bold.append(is_bold)
                continue
            text += ch
            bold.append(is_bold)
        text = text.strip()
        if text or label:
            lines.append(Line(text, auto_label=label, bold_chars=bold_end(text, bold),
                              heading_style=name.startswith("heading")))
            label = ""
    # An empty automatically numbered paragraph shows only its number in Word.
    return [line for line in lines if line.text]


def _table_lines(table, numbering):
    out = []
    for row in table.rows:
        cells, seen = [], set()
        for cell in row.cells:
            if cell._tc in seen:  # a merged cell is reported once per column
                continue
            seen.add(cell._tc)
            found = []
            for block in _blocks(cell._tc):
                if block.tag == qn("w:tbl"):
                    found += _table_lines(Table(block, cell), numbering)
                else:
                    found += _paragraph_lines(Paragraph(block, cell), numbering)
            if found:
                cells.append(found)
        if not cells:
            continue
        if len(cells) == 1:
            out += cells[0]
        elif (len(cells) == 2 and len(cells[0]) == 1 and not cells[0][0].auto_label
              and ONLY_LABEL.match(cells[0][0].text) and any(c.isdigit() or c in "()." for c in cells[0][0].text)):
            # Contract laid out as a table: clause number in one column, text in the other.
            first = cells[1][0]
            first.auto_label = first.auto_label or cells[0][0].text
            out += cells[1]
        else:
            out.append(Line(" | ".join(
                " ".join((f"{line.auto_label} " if line.auto_label else "") + line.text for line in c)
                for c in cells)))
    return out


def _style_value(style, get):
    while style is not None:
        value = get(style)
        if value is not None:
            return value
        style = style.base_style
    return None


class _Numbering:
    def __init__(self, document):
        self.abstract, self.nums, self.counters = {}, {}, {}
        self.used = set()
        try:
            root = document.part.numbering_part.element
        except (KeyError, NotImplementedError):
            return
        for a in root.findall(qn("w:abstractNum")):
            self.abstract[a.get(qn("w:abstractNumId"))] = {
                int(l.get(qn("w:ilvl"))): _level(l) for l in a.findall(qn("w:lvl"))}
        for n in root.findall(qn("w:num")):
            overrides, levels = {}, {}
            for o in n.findall(qn("w:lvlOverride")):
                i = int(o.get(qn("w:ilvl")))
                start = o.find(qn("w:startOverride"))
                if start is not None:
                    overrides[i] = int(start.get(qn("w:val")))
                if o.find(qn("w:lvl")) is not None:
                    levels[i] = _level(o.find(qn("w:lvl")))
            self.nums[n.get(qn("w:numId"))] = (n.find(qn("w:abstractNumId")).get(qn("w:val")), overrides, levels)

    def label(self, paragraph):
        """The number Word shows before this paragraph, or ''. Advances the count."""
        num_id = level = None
        sources = [paragraph._p.pPr]
        style = paragraph.style
        while style is not None:
            sources.append(style.element.find(qn("w:pPr")))
            style = style.base_style
        for ppr in sources:
            num = None if ppr is None else ppr.find(qn("w:numPr"))
            if num is None:
                continue
            i, l = num.find(qn("w:numId")), num.find(qn("w:ilvl"))
            if num_id is None and i is not None:
                num_id = i.get(qn("w:val"))
            if level is None and l is not None:
                level = int(l.get(qn("w:val")))
        level = level or 0
        if num_id in (None, "0") or num_id not in self.nums:
            return ""
        abstract_id, overrides, own = self.nums[num_id]
        levels = {**self.abstract.get(abstract_id, {}), **own}
        if level not in levels:
            return ""

        # Lists that share a definition share the count, unless one restarts it.
        counts = self.counters.setdefault(abstract_id, {})
        if (num_id, level) not in self.used and level in overrides:
            counts.pop(level, None)
            counts[level] = overrides[level] - 1
        self.used.add((num_id, level))
        for i in range(level):
            counts.setdefault(i, overrides.get(i, levels.get(i, {"start": 1})["start"]))
        counts[level] = counts.get(level, levels[level]["start"] - 1) + 1
        for i in [i for i in counts if i > level]:
            del counts[i]

        fmt = levels[level]
        if fmt["format"] in ("bullet", "none"):
            return ""
        def show(m):
            i = int(m[1]) - 1
            if i not in levels or i not in counts:
                return ""
            return _format(counts[i], "decimal" if fmt["legal"] else levels[i]["format"])
        return re.sub(r"%([1-9])", show, fmt["text"]).strip()


def _level(l):
    def val(tag, default):
        e = l.find(qn(tag))
        return default if e is None else e.get(qn("w:val"), default)
    return {"start": int(val("w:start", "1")), "format": val("w:numFmt", "decimal"),
            "text": val("w:lvlText", ""), "legal": l.find(qn("w:isLgl")) is not None}


def _format(n, kind):
    if kind == "lowerLetter":
        return to_letters(n).lower()
    if kind == "upperLetter":
        return to_letters(n)
    if kind == "lowerRoman":
        return to_roman(n).lower()
    if kind == "upperRoman":
        return to_roman(n)
    if kind == "decimalZero":
        return f"{n:02d}"
    return str(n)
