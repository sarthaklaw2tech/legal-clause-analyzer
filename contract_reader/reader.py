from __future__ import annotations

import io
from pathlib import Path

from .docx_lines import docx_lines
from .errors import ContractReadError
from .model import Contract
from .pdf_lines import pdf_lines
from .splitter import split_lines

OLE_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def read_contract(path) -> Contract:
    """Read a .pdf or .docx contract and split it into clauses.

    Raises ScannedPdfError for a PDF with no text, and ContractReadError for
    any other file that can't be read.
    """
    path = Path(path)
    if not path.is_file():
        raise ContractReadError(f"File not found: {path}")
    return read_contract_bytes(path.read_bytes(), path.name)


def read_contract_bytes(data: bytes, name: str) -> Contract:
    """The same for a file that is already in memory. Nothing is saved to disk."""
    start = data[:1024]

    # Go by the content, because files are often saved with the wrong extension.
    if b"%PDF-" in start:
        lines, warnings, removed = pdf_lines(io.BytesIO(data), name)
    elif start.startswith(b"PK"):
        lines, warnings, removed = docx_lines(io.BytesIO(data), name)
    elif start.startswith(OLE_MAGIC):
        raise ContractReadError(
            f"{name} is either an old Word 97-2003 file (.doc) or is protected "
            "with a password. Open it in Word, remove any password, and save it as .docx.")
    else:
        raise ContractReadError(f"{name} is not a PDF or a Word (.docx) file.")

    contract = split_lines(lines)
    contract.source = name
    contract.warnings = warnings + contract.warnings
    contract.removed = removed + contract.removed
    return contract
