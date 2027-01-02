"""What the main Acts say, in plain words, and which of them matter for a clause.

Nothing here decides whether a clause is good or bad. It answers "which laws does this clause
touch?", for the reader and for the AI that reads clauses (see clause_review/).
"""
from .library import Provision, always, load, matching

__all__ = ["Provision", "always", "load", "matching"]
