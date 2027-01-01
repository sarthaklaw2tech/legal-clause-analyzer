# Everyday-Wording Reader

The rules look for set wording. This second reader looks at what a sentence means, so
"the owner can walk in whenever he likes" and "the Lessor may enter without notice" lead to
the same finding.

- It runs on your own computer, needs no account, and sends nothing anywhere.
- It only ever says "needs review". It never says that a clause breaks the law.
- The Act and section always come from the rule that the finding belongs to.
- The checker works without it. If numpy or the model is missing, only the rules run, and the
  report says so.
- **It can be wrong, and it can miss problems. No lawyer has reviewed its topics or examples.**

## Use It From Your Own Code
```python
from meaning_reader import load_reader
from rulebook import check_clause

reader, note = load_reader()   # reader is None if it cannot run here; note says why
check_clause("The owner can walk in whenever he likes.", {"agreement_type": "lease"}, reader=reader)
```
`check_clause` without `reader` uses the rules alone. The upload page and the report use the
reader by default. To leave it out, add `--rules-only` to the report command.

## How It Works
1. A clause is split into sentences.
2. A small language model (30 MB) scores each sentence against the 70 problems in `topics.json`.
   It also knows what acceptable versions of those problems look like.
3. If it is at least 50% sure of a problem, the engine shows that as "needs review", unless a
   rule already found it, or the rule does not apply to this contract.
4. Where the law sets a number of days, such as 45 for paying a small supplier, a sentence whose
   times are all within the limit is not flagged, because the model reads numbers badly.

The model is run with numpy alone, in `network.py`.

## How Well It Works
`python scripts/measure_meaning_reader.py` scores it on `data/everyday_clauses.csv`. Those 266
made-up clauses were kept apart. They were never used for training. The first version of the model
was scored on them once. Later versions were scored on them too, to see that nothing was lost.

| | Problems flagged | Acceptable clauses wrongly flagged |
|---|---|---|
| Rules alone | 50 of 144 (35%) | 2 of 122 |
| This reader alone | 127 of 144 (88%) | 2 of 122 |
| Both together | 131 of 144 (91%) | 4 of 122 |

**Expect less on a real contract.** The same author wrote these clauses, the training examples
and the topics. In a harder practice test of an earlier version, on clauses chosen to sit close to the line, it found
69% of the problems and wrongly flagged about 5% of the acceptable clauses.

On the 28 clauses in unusual wording in `data/agreement_clauses.csv`, which were also not used for
training, the checker with this reader flags 18 of 21 problems. The rules alone flag 4. It
wrongly flags 1 of the 7 acceptable ones (`python scripts/measure_agreement_types.py`).

### On Real Drafting
The first version flagged too much in formal contracts. An independent reading of five contract
forms that government bodies publish online found 7 of its 9 findings there wrong. It was then
trained again with more formal clauses, lawful and unlawful.

| Real contracts | First version | Now |
|---|---|---|
| 60 published contracts, 2,708 sentences, read only after the last training | 62 flags | 26 flags |
| The five government forms, about 1,000 sentences | 8 to 9 flags | none |

On a first reading, about half of the 26 flags are needless, such as a choice of foreign law that
names no foreign court. The forms were used to find the faults, so they are no longer a fair test.
The reader also lost its two fair findings there. **On formal drafting, rely on the rules first. This
reader helps most with everyday words.** To repeat the count, see
`scripts/count_flags_on_contracts.py`.

A sentence is also left alone if a rule under the same section has already passed it.

Its usual mistakes are:
- taking a term for its opposite, when only a small word differs
- numbers and dates, such as pay "in the last week of February"
- problems outside its 70 topics, which it cannot see at all
- a contract whose text was cut in the middle of sentences, which causes wrong flags

A 20-page contract takes a few seconds more. A 65-page form took about 25 seconds more.

## What Was Compared
Practice scores on clauses that each method had not seen. Nothing was sent to an outside service.

| Approach | Result | Decision |
|---|---|---|
| Counting shared words | 0 to 3% of problems found at few false alarms | Too weak |
| Ready-made sentence models (four, 20 to 400 MB) | 7 to 34% found, with 10% false alarms. They cannot tell a problem from its opposite | Too weak |
| Small chat model, Qwen3 1.7B (1.1 GB) | 33% found | Too weak |
| Larger chat model, Qwen3 4B (2.5 GB) | 64% found in a small sample, no false alarms in 25, but 1.6 seconds for each question | Too slow and large for an ordinary laptop |
| bge-small trained on our examples (30 MB) | 69% found, about 5% false alarms, 0.02 seconds for each sentence | Chosen |
| bge-base trained in the same way (three times larger) | No better | Not needed |

The methods were tried on growing sets of examples, so small differences mean little.

## The Model and Its Licence
It starts from [BAAI/bge-small-en-v1.5](https://huggingface.co/BAAI/bge-small-en-v1.5), which is
under the MIT licence (`model/LICENSE.txt`). It was then trained on `training/examples.csv` and
`tests/wordings.csv`, where all clauses are made up, and on 800 ordinary sentences from published
contracts in the [CUAD collection](https://github.com/TheAtticusProject/cuad) by The Atticus
Project (licence CC BY 4.0). Those sentences are not in this repository.

To add a problem, add it to `topics.json`, add at least 15 problem clauses and 15 acceptable
look-alikes to `training/examples.csv`, and run `training/train.py`. The steps are at the top of
that file. Never add clauses from `data/` to the examples. Then write the new values into
`tests/meaning_reader_values.json`.
