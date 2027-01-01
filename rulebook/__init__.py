"""Rule-based checks of contract clauses against Indian law."""
from .engine import check_clause, check_contract, check_whole_contract, load_rules, load_suggestions

__all__ = ["check_clause", "check_contract", "check_whole_contract", "load_rules", "load_suggestions"]
