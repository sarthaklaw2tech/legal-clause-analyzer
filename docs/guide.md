# Guide to Legal Compliance Checker for Contracts and Agreements

How to use the checker in other ways, what the report holds, and how the rules work.
To open the upload page, see the [README](../README.md#try-it).

Screenshots: [the questions](questions.png), [a phone-sized screen](phone.png) and
[the message for a scanned file](scan-message.png).

## Use It From the Command Line
```
python -m pip install -r requirements.txt
python -m compliance_report samples/sample_employment_agreement.docx
```
It asks the same questions. Press Enter if you do not know an answer, and the
report will list it as missing. The report is saved as a Word file in the
`reports` folder. On a Mac, type `python3` instead of `python`.

**See sample reports:**
[employment](../samples/reports/employment_agreement_report.md)
([Word version](../samples/reports/employment_agreement_report.docx)),
[services](../samples/reports/services_agreement_report.md),
[lease](../samples/reports/lease_deed_report.md),
[loan](../samples/reports/loan_agreement_report.md),
[confidentiality](../samples/reports/nda_report.md),
[shareholders](../samples/reports/shareholders_agreement_report.md) and
[software](../samples/reports/software_agreement_report.md). They were made with the fixed rules
only, as the command line does. The AI works from the page.

To skip the questions, give the answers in the command:
```
python -m compliance_report samples/sample_lease_deed.pdf --agreement-type lease --state Delhi --no-questions -o reports/lease.md
```
`python -m compliance_report --help` lists every option.

## What Is in the Report
1. A summary, with the number of clauses for each result
2. The facts used, and which rules were held back by a missing fact
3. Each clause with its result, and the Act, section, finding, reason
   and a suggestion of what to change
4. Terms that may be missing from the contract
5. Points that a person must check by hand

"Not checked" means that no rule looked at the clause and no AI read it. It is not
a pass. With the fixed rules only, this is common: read those clauses yourself, or
choose an AI on the page.

Scanned contracts, old `.doc` files and Indian-language contracts cannot be
read yet. See [contract_reader/README.md](../contract_reader/README.md).

## The AI That Reads Each Clause
`law_library/provisions.json` holds 192 short entries on 32 laws. They are our own plain words,
not the text of the Acts. Some were compared with the law or with a summary of it online, and
**no lawyer has reviewed them**. Each has a link to where the law can be read.

For each clause the library picks the laws that matter, going by the heading and the words.
The page and the report list up to four of them, whether or not an AI is used. The free AI
first adds laws of its own choice from a list of all the titles, because the words alone do
not always lead to the right one. The online AI gets every law that fits this type of
contract. The AI then answers with a result, one law, the words it objects to, a reason and a
suggestion. Before anything is shown:
- the law must be one of those it was given,
- the words must stand in the clause,
- a law that has not started yet, or that depends on a fact nobody gave, makes a clause
  risky, never a violation,
- the free AI looks at each of its own objections a second time.

An AI can add a finding. It can never remove one that a rule made.

| | Free AI | Online AI |
|---|---|---|
| Runs in | Ollama, on this computer | Anthropic's service |
| Model | `gemma4:e4b` | Claude Opus 5.6 or Claude Sonnet 5.6 |
| Reads | One clause at a time | One clause at a time, with the whole contract in view |
| If Claude declines a clause | | Another Claude model is asked in its place |

The key for the online AI stays in the page until it is closed. It is never saved or logged.
Anthropic can keep what it receives for 30 days.

## The Results, and Using the Rules From Code
Each clause gets one of four results:

| In the code | On the page | In the report | Meaning |
|---|---|---|---|
| `non_compliant` | Likely violation, check with a lawyer | The same | A rule or the AI says the clause breaks the law. Once a lawyer approves the rule, this becomes "Violates the law" |
| `needs_review` | Risky | Needs review | The answer depends on a missing fact, an unconfirmed source, a duty that has not started, or judgement |
| `no_issue_found` | No issue found | The same | A rule or the AI looked at the clause and found no problem. Other points were not tested |
| `not_covered` | Not checked | The same | No rule looked at the clause, and no AI read it. This is not a pass |

To use the rules from your own code:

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
There are 180 rules. **All of them are drafts, and a lawyer has not reviewed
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
- 24 rules rest on a copy or a commentary, at least in part. These are marked
  "UNCONFIRMED" and never say more than `needs_review`.
- Notes that start with "GUESS" are assumptions to confirm.
- Words that mean the same, such as salary, wages and pay, are kept once in
  `rulebook/words.json`. A rule uses a list by its name, as in `<<pay>>`.
- A problem is raised only when the words that show it stand within 200 characters
  of each other, because real contracts have very long sentences. A rule can set a
  wider limit with `within`, as the rule on competing after leaving does.
- Ten rules cannot be tested from the wording alone, such as whether enough
  stamp duty was paid. They are listed for a person to check.

## Tests and Notebook
```
python -m pip install pytest reportlab pandas matplotlib PyPDF2
python -m pytest
```
- On every change, GitHub runs the tests on Windows, Mac and Linux. It also opens
  the start file on each, and checks the samples in Edge, Safari's engine
  and Firefox, including phone size and accessibility (`tests/browser/check.js`)
- The notebook with worked examples is `notebooks/clause_analyzer.ipynb`
- After adding a rule, add its suggestion to `rulebook/suggestions.json`
- After changing a rule, run `python samples/make_reports.py` to rebuild the
  sample reports

This repository is public, so do not add real client contracts or their
reports to it. Git ignores the `contracts` and `reports` folders, so keep them
there.
