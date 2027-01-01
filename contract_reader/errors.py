class ContractReadError(Exception):
    """The file could not be read. The message is written for the end user."""


class ScannedPdfError(ContractReadError):
    """The PDF holds pictures of pages and no text to read."""
