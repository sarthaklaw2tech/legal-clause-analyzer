# Legal Clause Analyzer v3: Indian Law Rulebook

A Python tool that checks contract clauses against rules of Indian law.
Each finding names the Act and section and gives the reason.

It is a first screen for a lawyer to review, not legal advice.

## Built By
Sarthak Sharma | Lawyer → Data Science & AI

## What This Does
- Takes a plain list of clause texts and facts about the parties
  (supplier size, consumer contract, foreign party)
- Checks each clause against the rules in `rulebook/rules.json`
- Reports one of four results for each clause:
  - `non_compliant`: a rule says the clause breaks the law
  - `needs_review`: the answer depends on a missing fact or on judgement
  - `no_issue_found`: a rule looked at the clause and found no problem
  - `not_covered`: no rule looked at the clause, which is not a pass

```python
from rulebook import check_contract

check_contract(
    ["The Buyer shall pay each invoice within 120 days of receipt."],
    {"supplier_size": "small"},
)
# non_compliant: MSMED Act, 2006, section 15
```

## Rules So Far
| Act | Section | What it checks |
|---|---|---|
| Indian Contract Act, 1872 | 27 | Non-compete clauses, including the goodwill exception |
| Indian Contract Act, 1872 | 28 | Short time limits for bringing a claim |
| Indian Contract Act, 1872 | 56 | Force majeure |
| Indian Contract Act, 1872 | 74 | Penalties and liquidated damages |
| MSMED Act, 2006 | 15, 16 | 45-day payment limit and interest on late payment |
| Consumer Protection Act, 2019 | 2(46) | One-sided termination in consumer contracts |

Each rule links to its source and gives the date it was checked. Notes that
start with "GUESS" have not been confirmed. There is no foreign-party rule yet.
Accuracy has not been measured.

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
- rulebook/: the rules (`rules.json`) and the code that applies them
- tests/: tests for the rulebook
- notebooks/: Jupyter notebook with worked examples
- data/: source PDF and outputs

## How to Run It
1. Clone this repository
2. Install requirements: pandas, matplotlib, PyPDF2, pytest
3. Open notebooks/clause_analyzer.ipynb and run all cells
4. Run the tests with `python -m pytest`

This repository is public, so do not add real client contracts to it.
