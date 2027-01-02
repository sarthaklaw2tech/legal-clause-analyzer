# Legal Compliance Checker for Contracts and Agreements

**Checks contracts and agreements against Indian law.**

[![Tests](https://github.com/sarthaklaw2tech/Legal-Compliance-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/sarthaklaw2tech/Legal-Compliance-checker/actions/workflows/tests.yml)
[![MIT licence](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

Upload a contract. Every clause is set next to the laws that matter for it, and you see
which clauses likely violate the law, which are risky and which terms may be missing.
Each finding shows the clause, the Act and section, the reason and what to change.
It runs on your own computer. The contract leaves it only if you choose the online AI and confirm.

**Built by Sarthak Sharma** | Lawyer → Data Science & AI

![The result page for a made-up shareholders' agreement](docs/result.png)

## What It Does
- **Reads real files.** It splits PDF and Word contracts into numbered clauses,
  schedules and signatures, and says so when a file is a scan.
- **Answers for every clause, with the AI you choose.** Each clause is read next to the
  matching laws from a library of 192 entries on 32 laws: Companies, Contract, DPDP, IT,
  Copyright, Patents, Trade Marks, Competition, Limitation, Arbitration and more. Use a
  **free AI on your own computer**, or **Claude online with your own key**.
- **Does not let the AI invent law.** It may only point to an entry in the library, and it
  must quote the clause. An answer that fails either check is not shown as a finding.
- **Checks 180 fixed rules** from more than 30 Acts, Codes and RBI directions, in five areas: validity, money and tax,
  data and IP, liability and competition, and disputes. They cover employment,
  services, lease and loan agreements first, and stamp duty in ten States.
- **Understands everyday wording.** A small language model, trained for this project,
  finds problems that are not written in legal language. It works offline.
- **Explains itself.** Every finding quotes the clause and links to its source. A
  clause that nothing looked at says "Not checked", never "OK".
- **Writes a Word report** to hand to a lawyer.

**This is a first screen for a lawyer, not legal advice.** The rules are drafts that
have not had legal review, and about half of the findings on real documents were fair.
See [Accuracy](#accuracy).

## Try It
1. Install [Python](https://www.python.org/downloads/) 3.9 or later. On Windows,
   tick "Add Python to PATH".
2. On GitHub, choose **Code > Download ZIP**, then unzip it.
3. Start the checker:
   - **Windows:** double-click `start-windows.bat`. If Windows shows a warning,
     choose More info, then Run anyway.
   - **Mac:** double-click `start-mac.command`. If the Mac blocks it, open System
     Settings > Privacy & Security and choose Open Anyway. Or open Terminal, type
     `python3` and a space, drag `start.py` into the window, and press Enter.
   - **Linux:** run `python3 start.py` in the folder.
4. The page opens in your browser. Choose your own file, or select one of the seven
   made-up contracts, such as **Shareholders or investment**.
5. Choose who reads the clauses:

| Choice | Cost | Where the contract goes | What you need |
|---|---|---|---|
| Fixed rules only | Free | Stays on your computer | Nothing more. Many clauses will say "Not checked" |
| Rules and a free AI | Free | Stays on your computer | [Ollama](https://ollama.com/download), a model of 6 to 10 GB that the page downloads for you, and about 8 GB of free memory |
| Rules and Claude online | Charged to your key, roughly US$0.50 for 15 clauses | To Anthropic, after you confirm | An [Anthropic API key](https://platform.claude.com/) and Python 3.10 or later |

The first start needs the internet and can take a few minutes. After that it works
offline. Close the small window to stop.

**Only want to look?** Read a sample report:
[employment](samples/reports/employment_agreement_report.md),
[services](samples/reports/services_agreement_report.md),
[lease](samples/reports/lease_deed_report.md),
[loan](samples/reports/loan_agreement_report.md),
[confidentiality](samples/reports/nda_report.md),
[shareholders](samples/reports/shareholders_agreement_report.md) or
[software](samples/reports/software_agreement_report.md). These were made with the fixed rules only.
Here is the shareholders' agreement [read by the free AI as well](samples/reports/shareholders_agreement_with_ai.docx).

**Privacy:** other computers cannot open the page. The contract is kept in memory
while it is checked, and is not saved or logged. It is sent to Anthropic only if you
choose the online AI, type your key and press "Send the contract and read it".

## How It Works
```mermaid
flowchart LR
    A[PDF or Word contract] --> B[contract_reader<br>splits it into clauses]
    B --> C[rulebook<br>180 rules, kept as data]
    B --> D[meaning_reader<br>small language model]
    F[Answers about the contract<br>State, parties, type] --> C
    C --> E[compliance_report<br>web page and Word report]
    D --> E
    B --> G[law_library<br>laws that matter for the clause]
    G --> H[clause_review<br>AI on this computer or online]
    H -->|law and quote are checked| E
```

- **The rules are data, not code.** Each one is a JSON entry with its Act, section,
  sources, conditions and the wording it looks for, so a lawyer can review it.
- **The everyday-wording model only asks for a review.** It can never call a clause unlawful by itself.
- **The page needs no web framework.** It uses Python's own server, answers only on
  this computer, and refuses requests from other websites.

The [guide](docs/guide.md) covers the command line, the report, the rule format and
use from your own code.

## Accuracy
**With the free AI**, on a made-up consultancy agreement of 20 clauses that was read once,
after all changes to the software:

| | Problems flagged | Fair clauses wrongly flagged |
|---|---|---|
| Fixed rules only | 2 of 8 | 1 of 12 |
| Rules and the free AI | 8 of 8 | 2 of 12 |

An earlier version flagged 8 of 9 problems in another contract. These are small numbers
and the problems were clear ones, so expect less on a real contract. The online AI has not
been measured, and was only tried with a pretend service.

**With the fixed rules and the everyday-wording model only**, on 240 invented clauses that
were kept from the rule writing:

| Unseen clauses | Result |
|---|---|
| Clauses that break the law, flagged | 69 of 88 (78%) |
| Risky clauses, flagged | 24 of 40 (60%) |
| Lawful clauses called a violation | 0 of 112 |

**Real documents are harder.** On eight documents that government bodies publish,
21 of 41 findings looked fair on first sight, and only 1 of 7 "likely violations"
did. What the checker missed there was not counted.

The clauses, their labels and the judgement of what is fair were made with AI
help, and no lawyer has checked them. Some kinds of mistake were described to
the rule writer between versions. [docs/accuracy.md](docs/accuracy.md) gives every
figure and its limits.

## Limits
- It cannot read scans, old `.doc` files or contracts in Indian languages.
- Without an AI it misses about 1 in 5 unlawful clauses in the test above. Those say "Not
  checked", so read them yourself.
- An AI can be wrong in both directions. "No issue found" is not a promise that a clause is lawful.
- The free AI takes about a minute a clause on four processor cores without a
  graphics card.
- 24 of the 180 rules rest on a copy or a commentary. They are marked and never
  say more than "Risky".

## Built With
Python, numpy, pdfplumber, python-docx, plain JavaScript and pytest. The model is
trained from BAAI/bge-small-en-v1.5 (MIT licence). GitHub Actions runs the tests on
Windows, Mac and Linux, and uses the page in Edge, Safari's engine and Firefox.

The code, rules, law summaries and tests were written with an AI assistant, Claude.

## Project Structure
| Folder | What it holds |
|---|---|
| `contract_reader/` | Reads PDF and Word contracts ([details](contract_reader/README.md)) |
| `rulebook/` | The rules, suggestions, stamp rates and the code that applies them |
| `meaning_reader/` | The model and the examples it learned from ([details](meaning_reader/README.md)) |
| `law_library/` | What 32 laws say, in plain words, and how a clause is matched to them |
| `clause_review/` | The AI that reads each clause, on this computer or online |
| `compliance_report/` | The upload page and the report |
| `samples/` | Made-up contracts and their reports |
| `scripts/`, `data/` | Accuracy measurements and the test clauses |
| `tests/` | Tests for every part |
| `notebooks/` | Worked examples, and where the project began |

To run the tests:
```
python -m pip install -r requirements.txt pytest reportlab
python -m pytest
```

This repository is public, so do not add real client contracts or their reports to it.

## Licence
This project is open source under the [MIT licence](LICENSE). You may use, change and
share it, also in paid work, if you keep the copyright and licence notice. It comes
with no warranty, and it is not legal advice.

The copy of the Indian Contract Act in `data/` is not covered by that licence.
[CREDITS.md](CREDITS.md) lists it, the model this one was trained from, and the other
work used here.

## Why I Built This
A contract can look fine and still hold a clause that the law does not allow, or
leave out a term that it should have. Those rules are spread over many Acts, so this is
hard to see by reading the contract alone.

I wanted to make that check easy. Anyone should be able to upload a contract or
agreement and see three things: which clauses may violate the law, which are risky,
and what has not been complied with. Each answer should name the Act and section, so
that the reader can check it and take it to a lawyer.

I am a law graduate moving into Data Science and AI, and this project brings the two
together. It works with actual Indian statutes instead of a toy dataset. It is also
open about what it cannot do, because a wrong answer about the law can do harm.

It began as a notebook that gave clauses a risk score by keyword.
[docs/version-2.md](docs/version-2.md) says what was wrong with those scores and why
legal rules replaced them.
