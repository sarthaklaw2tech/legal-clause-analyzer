"""Write the blocks from layout.py as a Word or Markdown file."""
import html
import io
import re
from pathlib import Path

import docx
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from .layout import LIKELY, STATUS, layout

SHADES = {STATUS["non_compliant"]: "F8D7DA", LIKELY: "F8D7DA", STATUS["needs_review"]: "FFF3CD",
          STATUS["no_issue_found"]: "DDF0E0", STATUS["not_covered"]: "E7E9EC", "MISSING": "FFF3CD"}


def save_report(report, path):
    """Write the report as .docx or .md, going by the ending of the path."""
    path = Path(path)
    writer = {".docx": _save_docx, ".md": _save_markdown}.get(path.suffix.lower())
    if writer is None:
        raise ValueError(f"The report can be saved as .docx or .md, not {path.suffix or 'a file with no ending'}.")
    path.parent.mkdir(parents=True, exist_ok=True)
    writer(layout(report), path)
    return path


def report_bytes(report):
    """The Word report in memory, for a caller that must not save it to disk."""
    file = io.BytesIO()
    _save_docx(layout(report), file)
    return file.getvalue()


# Markdown

def _md(text, in_table=False):
    """Contract text is printed as it is, never read as formatting."""
    pieces = re.split(r"(https?://[\w./?=&%:#~+-]+)", html.escape(text, quote=False))
    pieces[::2] = [re.sub(r"([\\`*_\[\]|~])", r"\\\1", piece) for piece in pieces[::2]]  # links stay as they are
    text = "".join(pieces)
    if not in_table:
        text = re.sub(r"(?m)^(\s*)([#>+=-]|\d+(?=[.)]))", _guard, text)
    return text.replace("\n", "<br>")


def _guard(m):
    """Stop a line from starting a heading, quote or list."""
    return m[1] + (m[2] + "\u200b" if m[2].isdigit() else "\\" + m[2])


def _save_markdown(blocks, path):
    out = []
    for kind, *data in blocks:
        if kind in ("title", "heading", "subheading"):
            out.append("#" * ("title", "heading", "subheading").index(kind) + "# " + _md(data[0], True))
        elif kind == "para":
            out.append(_md(data[0]))
        elif kind == "notice":
            out.append("> **" + _md(data[0]) + "**")
        elif kind == "bullets":
            out.append("\n".join("- " + _md(t) for t in data[0]))
        elif kind == "table":
            lines = ["| " + " | ".join(_md(cell, True) for cell in row) + " |" for row in [data[0], *data[1]]]
            out.append("\n".join([lines[0], "|" + " --- |" * len(data[0]), *lines[1:]]))
        elif kind == "fields":
            out.append("| | |\n|---|---|\n" + "\n".join(f"| **{_md(k, True)}** | {_md(v, True)} |" for k, v in data[0]))
    path.write_text("\n\n".join(out) + "\n", encoding="utf-8")


# Word

def _clean(text):
    """Word files cannot hold control characters, which some PDFs contain."""
    return re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", text)


def _shade(cell, colour):
    shade = OxmlElement("w:shd")
    for name, value in (("val", "clear"), ("color", "auto"), ("fill", colour)):
        shade.set(qn("w:" + name), value)
    cell._tc.get_or_add_tcPr().append(shade)


def _table(d, rows, widths, header):
    table = d.add_table(rows=0, cols=len(widths))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    for column, width in zip(table.columns, widths):
        column.width = Cm(width)
    for n, row in enumerate(rows):
        cells = table.add_row().cells
        for i, (cell, text, width) in enumerate(zip(cells, row, widths)):
            cell.width = Cm(width)
            run = cell.paragraphs[0].add_run(_clean(text))
            run.font.size = Pt(9.5)
            cell.paragraphs[0].paragraph_format.space_after = Pt(2)
            run.bold = (n == 0) if header else (i == 0)
            if header and n == 0:
                _shade(cell, "D9E2EC")
            else:
                for label, colour in SHADES.items():
                    if text == label or (not header and i == 1 and row[0] == "Result" and text.startswith(label)):
                        _shade(cell, colour)
        props = table.rows[n]._tr.get_or_add_trPr()
        props.append(OxmlElement("w:cantSplit"))
        if header and n == 0:
            props.append(OxmlElement("w:tblHeader"))
    d.add_paragraph().paragraph_format.space_after = Pt(4)


def _save_docx(blocks, file):
    """file is a path, or an open binary file."""
    d = docx.Document()
    section = d.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2)
    section.top_margin = section.bottom_margin = Cm(2)
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(10.5)
    for kind, *data in blocks:
        if kind in ("title", "heading", "subheading"):
            d.add_heading(_clean(data[0]), ("title", "heading", "subheading").index(kind))
        elif kind == "para":
            d.add_paragraph(_clean(data[0]))
        elif kind == "notice":
            run = d.add_paragraph().add_run(_clean(data[0]))
            run.bold = True
            run.font.color.rgb = RGBColor(0x9C, 0x1C, 0x1C)
        elif kind == "bullets":
            for text in data[0]:
                d.add_paragraph(_clean(text), style="List Bullet")
        elif kind == "table":
            widths = [3, 1.8, 2.2, 10] if len(data[0]) == 4 else [5.5, 3, 8.5]
            _table(d, [data[0], *data[1]], widths, header=True)
        elif kind == "fields":
            _table(d, data[0], [3.2, 13.8], header=False)
    d.core_properties.author = ""
    d.core_properties.title = _clean(blocks[0][1])
    d.save(file if hasattr(file, "write") else str(file))
