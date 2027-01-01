"""Read a contract from a PDF or Word file and split it into numbered clauses.

    from contract_reader import read_contract
    contract = read_contract("samples/sample_leave_and_licence.pdf")
    for clause in contract.clauses:
        print(clause.number, clause.heading, clause.text)
"""
from .errors import ContractReadError, ScannedPdfError
from .model import Clause, Contract
from .reader import read_contract

__all__ = ["read_contract", "Clause", "Contract", "ContractReadError", "ScannedPdfError"]
