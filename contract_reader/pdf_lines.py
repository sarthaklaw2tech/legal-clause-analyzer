"""Turn a PDF into lines of text, without page headers and footers."""
from __future__ import annotations

import re
from collections import Counter

import pdfplumber
from pdfminer.pdfdocument import PDFPasswordIncorrect

from .errors import ContractReadError, ScannedPdfError
from .model import Line, bold_end

# Guess: a page that is mostly picture and has fewer letters than this is a scan.
# It leaves room for a scanner app's stamp such as "Scanned with CamScanner".
SCAN_MAX_CHARS = 60
SCAN_IMAGE_SHARE = 0.5
EDGE_LINES = 2  # how many lines at the top and bottom can be header or footer

PAGE_NUMBER = re.compile(r"^(?:page\s*)?[-–—\[(]*\s*(\d{1,4})\s*[-–—\])]*(?:\s*(?:of|/|\|)\s*\d{1,4})?$", re.I)


def pdf_lines(file, name):
    """file is an open binary file. name is used in messages."""
    try:
        pdf = pdfplumber.open(file)
    except Exception as e:
        cause = e.args[0] if e.args else None
        if isinstance(e, PDFPasswordIncorrect) or isinstance(cause, PDFPasswordIncorrect):
            raise ContractReadError(
                f"{name} is protected with a password. Save a copy without it and try again.") from e
        raise ContractReadError(f"{name} is damaged or is not a valid PDF.") from e

    with pdf:
        pages, scans, picture_with_text, empty = [], [], [], []
        all_gaps = []
        try:
            for n, page in enumerate(pdf.pages, 1):
                lines, gaps = _page_lines(page, n)
                all_gaps.append(gaps)
                letters = sum(ch.isalnum() for line in lines for ch in line.text)
                big_picture = _image_share(page) >= SCAN_IMAGE_SHARE
                if big_picture and letters < SCAN_MAX_CHARS:
                    scans.append(n)
                elif big_picture:
                    picture_with_text.append(n)
                elif not letters:
                    empty.append(n)
                pages.append(lines)
                page.close()
        except Exception as e:
            raise ContractReadError(f"{name} is damaged: page {len(pages) + 1} can't be read.") from e

    if len(scans) + len(empty) == len(pages):
        if scans:
            raise ScannedPdfError(
                f"{name} is a scan: its pages are pictures with no text to read. "
                "Run it through OCR (text recognition) first, or use the original Word file.")
        raise ScannedPdfError(
            f"{name} has no text to read. It may be a scan or a drawing of the pages. "
            "Run it through OCR (text recognition) first, or use the original Word file.")

    _mark_paragraphs(pages, all_gaps)
    warnings = []
    if scans:
        warnings.append(f"Page {_join(scans)} is a scanned picture. Anything written there is "
                        "missing from the clause list.")
    if empty:
        warnings.append(f"Page {_join(empty)} has no readable text.")
    if picture_with_text:
        warnings.append(f"Page {_join(picture_with_text)} is a picture with text behind it, probably from "
                        "OCR. Check the wording, because OCR makes mistakes.")
    if any("(cid:" in line.text for lines in pages for line in lines):
        warnings.append("Some letters could not be decoded from the PDF's fonts and show as (cid:...).")

    removed = _strip_headers_and_footers(pages)
    return [line for lines in pages for line in lines], warnings, removed


def _join(numbers):
    return ", ".join(map(str, numbers))


def _image_share(page):
    area = float(page.width * page.height) or 1.0
    largest = 0.0
    for im in page.images:
        w = min(im["x1"], page.width) - max(im["x0"], 0)
        h = min(im["bottom"], page.height) - max(im["top"], 0)
        largest = max(largest, max(w, 0) * max(h, 0) / area)
    return largest


def _page_lines(page, number):
    # Some programs fake bold by printing each letter twice. Removing the copies is slow, so look first.
    places = Counter((c["text"], round(c["x0"]), round(c["top"])) for c in page.chars if not c["text"].isspace())
    if sum(n - 1 for n in places.values()) > 5:
        page = page.dedupe_chars()
    raw = page.extract_text_lines(return_chars=True)
    out, gaps, last = [], [], None  # gaps[i] is the distance from line i - 1 to line i
    for r in raw:
        text = " ".join(r["text"].split())
        if not text:
            continue
        flags = iter([bool(re.search(r"bold|black|heavy|demi", ch["fontname"], re.I))
                      for ch in r["chars"] for letter in ch["text"] if not letter.isspace()])
        bold = [False if ch.isspace() else next(flags, False) for ch in text]
        out.append(Line(text, page=number, bold_chars=bold_end(text, bold)))
        gaps.append(0 if last is None else r["top"] - last)
        last = r["top"]
    return out, gaps


def _mark_paragraphs(pages, all_gaps):
    """A gap clearly wider than the usual line spacing starts a paragraph."""
    def usual(gaps):
        # A low quarter, not the middle: with one-line clauses most gaps are paragraph gaps.
        close = sorted(g for g in gaps if g > 3)
        return close[len(close) // 4] if close else float("inf")

    whole = usual([g for gaps in all_gaps for g in gaps])
    for lines, gaps in zip(pages, all_gaps):
        # A page of only one-line paragraphs looks evenly spaced, so compare with the whole file too.
        spacing = min(whole, usual(gaps))
        for line, gap in zip(lines, gaps):
            line.new_paragraph = gap > spacing * 1.25


def _strip_headers_and_footers(pages):
    """Remove, in place, lines that repeat at the edge of most pages."""
    removed = []
    for edge in ("top", "bottom"):
        for _ in range(EDGE_LINES):
            at = 0 if edge == "top" else -1
            edges = [(p, lines[at].text) for p, lines in enumerate(pages) if lines]
            shapes = Counter(re.sub(r"\d+", "#", t).lower() for _, t in edges)
            offsets = Counter(int(m[1]) - p for p, t in edges if (m := PAGE_NUMBER.match(t)))
            hit = False
            for p, text in edges:
                m = PAGE_NUMBER.match(text)
                if m:
                    # A lone number is a page number only if it counts up with the pages.
                    drop = offsets[int(m[1]) - p] >= 2 or not text.isdigit() or len(pages) == 1
                else:
                    count = shapes[re.sub(r"\d+", "#", text).lower()]
                    drop = (count >= 2 and count > len(edges) / 2
                            and not re.fullmatch(r"[\W_]+", text))
                if drop:
                    removed.append(f"page {p + 1}: {text}")
                    del pages[p][at]
                    hit = True
            if not hit:
                break
    return removed
