"""Spot problems by the meaning of the words, so that everyday wording is not missed.

    from meaning_reader import load_reader
    reader, note = load_reader()          # reader is None if it cannot run here
    check_clause(text, facts, reader=reader)

It runs on this computer and sends nothing out. It adds to the rules in rulebook/,
and never replaces them.
"""
from .reader import Reader, load_reader  # noqa: F401
