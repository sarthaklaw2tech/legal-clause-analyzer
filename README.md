# Contract Checker for Indian Law

[![Tests](https://github.com/sarthaklaw2tech/legal-clause-analyzer/actions/workflows/tests.yml/badge.svg)](https://github.com/sarthaklaw2tech/legal-clause-analyzer/actions/workflows/tests.yml)

Upload a contract and see which clauses likely violate Indian law, which are risky and
which terms may be missing. Each finding shows the clause, the Act and section,
the reason and a suggestion of what to change.

It runs on your own computer, so the contract stays private. It is made for
employment, services, lease and loan agreements first.

**This is a first screen for a lawyer, not legal advice.** The rules and
suggestions are drafts that a lawyer has not reviewed yet.

Built by Sarthak Sharma | Lawyer → Data Science & AI

![The result page for a made-up employment agreement](docs/result.png)

## Check a Contract
1. Install [Python](https://www.python.org/downloads/) 3.9 or later. On
   Windows, tick "Add Python to PATH" while installing.
2. Download this project: **Code > Download ZIP** on GitHub, then unzip it.
3. Open the unzipped folder and start the checker:
   - **Windows:** double-click `start-windows.bat`. If Windows shows a warning,
     choose More info, then Run anyway.
   - **Mac:** double-click `start-mac.command`. If the Mac blocks it, open
     System Settings > Privacy & Security and choose Open Anyway.
   - **Linux, or if that does not work:** open a terminal in the folder and type
     `python3 start.py` (on Windows, `python start.py`).
4. The page opens in your browser. Choose a PDF or Word contract, answer the
   questions, and select **Check this contract**.

The first start installs what it needs, so it needs the internet and can take a
few minutes. After that it works offline. Keep the small window open while you
use the page, and close it to stop.

To try it, use one of the made-up contracts in the `samples` folder.

The page shows the problems first: likely violations to check with a lawyer,
risky clauses and terms that may be missing. Each has the Act, the section and the reason.
Clauses that no rule looked at are marked "Not checked". You can download the
result as a Word report.

**Privacy:** the page runs on your own computer and other computers cannot open
it. The contract is kept in memory only while it is checked. It is not saved,
logged or sent anywhere. The result goes when you close the page, unless you
download the report.

Screenshots: [the questions](docs/questions.png), [a phone-sized screen](docs/phone.png) and
[the message for a scanned file](docs/scan-message.png).

## Use It From the Command Line
```
python -m pip install -r requirements.txt
python -m compliance_report samples/sample_employment_agreement.docx
```
It asks the same questions. Press Enter if you do not know an answer, and the
report will list it as missing. The report is saved as a Word file in the
`reports` folder. On a Mac, type `python3` instead of `python`.

**See sample reports:**
[employment](samples/reports/employment_agreement_report.md)
([Word version](samples/reports/employment_agreement_report.docx)),
[services](samples/reports/services_agreement_report.md),
[lease](samples/reports/lease_deed_report.md) and
[loan](samples/reports/loan_agreement_report.md).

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

"Not checked" means that no rule looked at the clause. It is not a pass. In
the four sample reports, 8 of the 27 numbered clauses are "Not checked". Some
are real terms, such as probation, hours of work and leave, so read those
yourself.

Scanned contracts, old `.doc` files and Indian-language contracts cannot be
read yet. See [contract_reader/README.md](contract_reader/README.md).

## How It Works
- `contract_reader/` splits the contract into clauses
- `rulebook/` checks them, using the facts about the contract
- `meaning_reader/` looks for the same problems in everyday wording. It is a small
  language model that runs on your computer, and it only ever says `needs_review`
- `compliance_report/` asks for the facts and writes the report. Its `web.py`
  and `page/` are the upload page
- Checks each clause against the rules in `rulebook/rules/`, and takes the
  suggestion from `rulebook/suggestions.json`
- Reports one of four results for each clause:
  - `non_compliant`: a rule says the clause breaks the law. The page and the
    report call this "Likely violation, check with a lawyer" until a lawyer
    approves the rule
  - `needs_review`: the answer depends on a missing fact, an unconfirmed
    source, a duty that has not started, or judgement
  - `no_issue_found`: a rule looked at the clause and found no problem
  - `not_covered`: no rule looked at the clause, which is not a pass. The
    report calls this "Not checked"
- Looks at the whole contract for terms that are missing, such as
  registration or stamp duty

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

## Accuracy
The fairest figures come from 240 invented clauses that the rule writers did not
see. They cover employment, services, lease and loan agreements, half in formal
and half in everyday wording. "Flagged" means `non_compliant` or `needs_review`.
These results use the rules and the everyday-wording reader together, as the page
and the report do (version 952e365, 2 January 2027):

| Unseen clauses | All | Formal | Everyday |
|---|---|---|---|
| Clauses that break the law, flagged | 69 of 88 (78%) | 35 of 44 | 34 of 44 |
| of these, called non-compliant outright | 40 | 27 | 13 |
| Clauses that break the law, shown as not checked | 19 of 88 | 9 of 44 | 10 of 44 |
| Risky clauses, flagged | 24 of 40 (60%) | 14 of 20 | 10 of 20 |
| Lawful clauses called non-compliant | 0 of 112 | 0 of 56 | 0 of 56 |
| Lawful clauses sent for review needlessly | 3 of 112 | 0 of 56 | 3 of 56 |
| Lawful clauses shown as not checked | 63 of 112 | 23 of 56 | 40 of 56 |

**So about 1 in 5 unlawful clauses and 2 in 5 of the risky ones are not
flagged.** All of those say "Not checked", which is why that result must be read
as "read it yourself". Without the reader, 50 of the 88 are flagged.

How independent this is: 160 of the clauses were fixed before the rules were
widened, and 21 of their 64 violations were flagged then. Later, some kinds of
wrong flag and missed problem were described to the rule writer, without the
clauses, and fixed. The cleanest figure is therefore the first score of the 80
clauses added last: 17 of 24 violations flagged, and of 48 lawful clauses none
called non-compliant and 2 sent for review. Claude wrote both the clauses and the
rules, in separate sessions, and no label has had legal review. See
[data/TEST_CLAUSES.md](data/TEST_CLAUSES.md) to run the measurement.

**On real documents, expect many wrong flags.** Real clauses are longer. Each row
below is a set of documents that government bodies publish online, scored the first
time the checker saw them. The faults found in one set were fixed before the next:

| Government documents, on first sight | Findings that look fair | "Non-compliant" findings that look fair |
|---|---|---|
| 4 forms and tenders (version e6e7c86) | 15 of 27 | 1 of 6 |
| 4 other forms and tenders (version f869040) | 6 of 14 | 0 of 1 |

So on real documents only about half of the findings were fair, and a
"non-compliant" result ("Likely violation" on the page) needs as much checking as any
other. Claude judged
which findings look fair, and no lawyer has checked that. The table does not show how
many real problems were missed.

The other figures below come from clauses whose author also worked on the rules
or the reader, so they are higher than you should expect.

On 54 invented test clauses, the rulebook gives the right answer for 28 (52%).
It catches 13 of the 30 problem clauses, each with the right Act and section,
and raises no false alarms on the 24 acceptable ones. It had no rule for 21.
The first run scored 21 of 54 and caught 9 of the 30.

For employment, services, lease and loan agreements there are 108 more invented
clauses. Here "flagged" means `non_compliant` or `needs_review`:

| Wording | Problems flagged | Acceptable clauses passed | Wrongly flagged |
|---|---|---|---|
| Usual wording, before the agreement rules | 4 of 48 | 2 of 32 | 1 |
| Usual wording, now | 48 of 48 | 32 of 32 | 0 |
| Unusual wording, rules alone | 4 of 21 | 2 of 7 | 0 |
| Unusual wording, with the everyday-wording reader | 18 of 21 | 2 of 7 | 1 |

**Do not read 48 of 48 as the accuracy on a real contract.** The same author
wrote those clauses and the rules, and had seen the clauses first.

A fairer picture comes from how the rules were widened. New clauses were written
in batches, and each batch was scored before the rules were changed to fit it:

| New clauses, on first sight | Result |
|---|---|
| Problems in long, standard legal clauses, 1 batch | 44 of 46 flagged (96%) |
| Problems in short or plain wording, 6 batches | 323 of 470 flagged (69%) |
| Problems hinted at in a roundabout way, 1 batch | 12 of 57 flagged (21%) |
| Lawful clauses that look like problems | about 1 in 20 wrongly flagged |

The misses and wrong flags were then fixed, and the clauses are now kept in
`tests/wordings.csv` as a test. One author wrote both sides here too, so expect
a lower score on contracts written by other people.

The figures above are for the rules alone, except where the table says otherwise.
The everyday-wording reader was scored on 266 other invented clauses that it had
not seen:

| Everyday wording | Problems flagged | Acceptable clauses wrongly flagged |
|---|---|---|
| Rules alone | 50 of 144 | 2 of 122 |
| Rules and the reader | 131 of 144 | 4 of 122 |

One author wrote those clauses and the examples it learned from, so expect less
on a real contract. See [meaning_reader/README.md](meaning_reader/README.md) for
its limits and the other methods that were compared.

The test labels have not had legal review either.

## Tools Used
- Python 3.9 or later
- The rulebook uses only the standard library
- numpy, and a small model trained from BAAI/bge-small-en-v1.5 (MIT licence), for
  the everyday-wording reader
- pdfplumber and python-docx to read contracts and write reports
- Pandas, Matplotlib and PyPDF2 for the notebook
- pytest for the tests

## Project Structure
- start.py, start-windows.bat, start-mac.command: open the upload page
- compliance_report/: the upload page, and the command that writes the report
- contract_reader/: reads PDF and Word contracts
- samples/: made-up contracts, and their reports in `samples/reports/`
- rulebook/: the rules (`rules/`), suggestions, State stamp rates and the code that applies them
- meaning_reader/: the everyday-wording reader, its model and the examples it learned from
- scripts/: measure accuracy on the test clauses in `data/`
- tests/: tests for every part
- notebooks/: Jupyter notebook with worked examples
- data/: source PDF and outputs

## Tests and Notebook
```
python -m pip install pytest reportlab pandas matplotlib PyPDF2
python -m pytest
```
- On every change, GitHub runs the tests on Windows, Mac and Linux. It also opens
  the start file on each, and checks all four samples in Edge, Safari's engine
  and Firefox, including phone size and accessibility (`tests/browser/check.js`)
- The notebook with worked examples is `notebooks/clause_analyzer.ipynb`
- After adding a rule, add its suggestion to `rulebook/suggestions.json`
- After changing a rule, run `python samples/make_reports.py` to rebuild the
  sample reports

This repository is public, so do not add real client contracts or their
reports to it. Git ignores the `contracts` and `reports` folders, so keep them
there.

## Why I Built This
As a law graduate transitioning into Data Science and AI,
I wanted to combine real legal domain knowledge with NLP
and data analysis — moving beyond toy datasets to work with
actual statutory text. This tool demonstrates how legal
expertise can directly inform rules that a pure engineer 
wouldn't know to build.

Version 2 was a notebook with keyword risk scores. Its corrections are in
[docs/version-2.md](docs/version-2.md).
