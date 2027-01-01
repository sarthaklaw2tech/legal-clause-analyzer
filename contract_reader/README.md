# Contract reader

Reads a contract from a PDF or Word (.docx) file and splits it into numbered clauses.

```
pip install -r contract_reader/requirements.txt
python -m contract_reader samples/sample_leave_and_licence.pdf          # readable list
python -m contract_reader samples/sample_services_agreement.docx --json
```

```python
from contract_reader import read_contract, ScannedPdfError

contract = read_contract("samples/sample_leave_and_licence.pdf")
for c in contract.clauses:
    print(c.part, c.number, c.heading, c.text)   # main 2.2(a) ...
contract.clause_texts()   # plain list: one full text per main clause, sub-clauses included
contract.warnings         # always show these to the user
```

From `notebooks/`, run `import sys; sys.path.insert(0, "..")` before the import.

## What it handles

- Numbers: `1.` `1.1` `1.1.1` `1)` `(1)` `1.0` `5A` `(a)` `(i)` `(A)` `I.` `Clause 1` `ARTICLE IV`, and Word's automatic numbers.
- Headings on their own line, in the same line (`Term. This ...`, `Term: ...`, `Term.- ...`) or above the number.
- Parties, recitals (`WHEREAS`), `NOW THIS DEED WITNESSETH`, schedules and annexures, and the signature block. `Clause.part` says which one a clause is in.
- Page headers, footers, page numbers and the contents list are taken out and kept in `contract.removed`.
- A scanned PDF raises `ScannedPdfError`. If only some pages are scans, such as stamp paper on page 1, a warning names them.

## Guesses

A number starts a clause only if it is the next one expected, so "under clause 7.2 above" is not split. These are judgement calls. The last three also leave a note in `Clause.guesses`.

- `(i)` after `(h)` is a letter if `(j)` follows, and Roman if `(ii)` follows.
- Up to 6 numbered items before `WHEREAS` are parties.
- A heading has at most 12 words.
- A page that is at least half picture and has under 60 letters is a scan.
- If numbers are skipped (up to 5), the clause is kept and a warning asks whether one is missing.
- A title alone above a number is that clause's heading.
- With no numbers at all, the contract is split at its headings, or else its paragraphs.

## Not handled yet

- Reading scans (OCR), old `.doc` files, and contracts in Hindi or other Indian languages.
- PDFs with two columns. Tables in a PDF come out as plain lines.
- Text in Word text boxes and footnotes. A warning says so when a file has them.
- A closing line after a list ("... and the Licensor may then end this agreement") is joined to the last item of the list.

## Samples and tests

There are five samples: services and employment agreements (Word), and a leave and licence agreement, lease deed and loan agreement (PDF). Everything in `samples/` is made up. Do not add real contracts, because this repository is public.

```
pip install pytest reportlab
python samples/make_samples.py
python -m pytest
```
