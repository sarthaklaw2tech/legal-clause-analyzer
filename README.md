# Legal Clause Analyzer v3: Indian Law Rulebook

A Python tool that checks contract clauses against rules of Indian law.
Each finding names the Act and section and gives the reason.

It is a first screen for a lawyer to review, not legal advice.

## Built By
Sarthak Sharma | Lawyer → Data Science & AI

## What This Does
- Takes a plain list of clause texts and facts about the contract, such as
  the agreement type, the State, the supplier's size or whether the buyer is
  a consumer
- Checks each clause against the rules in `rulebook/rules/`
- Reports one of four results for each clause:
  - `non_compliant`: a rule says the clause breaks the law
  - `needs_review`: the answer depends on a missing fact, an unconfirmed
    source, a duty that has not started, or judgement
  - `no_issue_found`: a rule looked at the clause and found no problem
  - `not_covered`: no rule looked at the clause, which is not a pass
- Looks at the whole contract for terms that are missing, such as
  registration or stamp duty

```python
from rulebook import check_contract, check_whole_contract

clauses = ["The Buyer shall pay each invoice within 120 days of receipt."]
facts = {"agreement_type": "supply", "supplier_size": "small"}

check_contract(clauses, facts)        # non_compliant: MSMED Act, 2006, section 15
check_whole_contract(clauses, facts)  # missing terms, and points for a person to check
```

Include the parties and signature parts of the contract in the list. Some
rules look for details that only appear there.

## The Rules
There are 130 rules. **All of them are drafts, and a lawyer has not reviewed
them yet.** Every finding says "not yet reviewed".

| Area | Laws |
|---|---|
| Validity | Contract, Stamp, Registration and Companies Acts |
| Money and tax | MSMED, Income-tax and CGST Acts, FEMA |
| Data and IP | DPDP, IT, Copyright, Patents and Trade Marks Acts |
| Liability and competition | Competition and Consumer Protection Acts, Insolvency Code |
| Disputes | Arbitration, Commercial Courts and Limitation Acts |
| State stamp duty | Ten States |
| Agreement types | Employment, services, lease and loan |

- Each rule gives its Act and section, its sources and how they were checked.
- 37 rules rest on a copy or a commentary, at least in part. These are marked
  "UNCONFIRMED" and never say more than `needs_review`.
- Notes that start with "GUESS" are assumptions to confirm.
- Ten rules cannot be tested from the wording alone, such as whether enough
  stamp duty was paid. They are listed for a person to check.

## Accuracy
On 54 invented test clauses, the rulebook gives the right answer for 24 (44%).
It catches 11 of the 30 problem clauses, each with the right Act and section,
and raises no false alarms on the 24 acceptable ones. It gave no answer on 26.

The first run scored 21 of 54 and caught 9 of the 30. The wording patterns were
then widened using other examples. About seven of the test clauses had been
seen by then, so the first run is the fairer measure.

The test labels have not had legal review either. The rules look for set
wording, so a problem written in an unusual way can be missed.

## Why I Built This
As a law graduate transitioning into Data Science and AI, 
I wanted to combine real legal domain knowledge with NLP 
and data analysis — moving beyond toy datasets to work with 
actual statutory text. This tool demonstrates how legal 
expertise can directly inform rules that a pure engineer 
wouldn't know to build.

## Corrections to Version 2
Version 2 gave sections of the Contract Act a keyword risk score from 1 to 10.
Version 3 removes that score because it was wrong on ordinary clauses. For
example, it labelled a force majeure clause as Coercion, 10 out of 10.

Some version 2 figures in this README were also wrong. The notebook output was:
- 18 sections in 10 categories, not 16
- 10 High Risk (55.6%), 5 Medium Risk (27.8%, not 33.3%) and
  3 Low Risk (16.7%, not 11.1%)

The version 2 output is kept in `data/ica_risk_analysis.csv` and
`data/risk_analysis_dashboard.png` for reference only.

The notebook also printed "Classifier accuracy: 100%" as fixed text. It now
counts matches on its 8 sample clauses and says this is not an accuracy score.

## Tools Used
- Python 3.9 or later
- The rulebook uses only the standard library
- Pandas, Matplotlib and PyPDF2 for the notebook
- pytest for the tests

## Project Structure
- rulebook/: the rules (`rules/`), State stamp rates and the code that applies them
- tests/: tests for the rulebook
- notebooks/: Jupyter notebook with worked examples
- data/: source PDF and outputs

## How to Run It
1. Clone this repository
2. Install requirements: pandas, matplotlib, PyPDF2, pytest
3. Open notebooks/clause_analyzer.ipynb and run all cells
4. Run the tests with `python -m pytest`

This repository is public, so do not add real client contracts to it.
