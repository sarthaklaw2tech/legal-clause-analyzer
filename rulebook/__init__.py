"""Rule-based checks of contract clauses against Indian law."""
from .engine import check_clause, check_contract, load_rules

__all__ = ["check_clause", "check_contract", "load_rules"]
