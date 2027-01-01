# Test clauses for measuring accuracy

`test_clauses.csv` holds 54 made-up clauses with the answer a checker should give.
No clause comes from a real contract. **Every label is a draft until the project
owner has reviewed it.** Nothing here is legal advice.

## Measure accuracy

```
python scripts/measure_accuracy.py                                      # the rules engine
python scripts/measure_accuracy.py --engine path/to/file.py:function    # another checker
```

Add `--output results.csv` for the result of each clause, or `--reviewed-only` to
use approved labels alone. `accuracy_baseline.csv` is the result for the
original notebook analyzer, since removed, counting its HIGH RISK score as
"non-compliant". It got 21 of 54 right and caught none of the 30 problems.

## Clauses for the four agreement types

`agreement_clauses.csv` holds 108 more made-up clauses for employment, services,
lease and loan agreements. Its labels are drafts too, and may also be
`needs_review`. 80 use usual contract wording and were written before the rules
that they test. 28 use everyday words and were written after those rules. Do not
change a rule just to pass one of them.

```
python scripts/measure_agreement_types.py
```

## Clauses the rule writers did not see

`unseen_clauses.csv` (160) and `unseen_clauses_fresh.csv` (80) hold made-up
clauses that were kept away from the people and tools writing the rules until
they were scored. Labels are `non_compliant`, `needs_review` or `compliant`, and
all are drafts. Clauses on personal data are labelled as if the main duties of
the DPDP Act, 2023 already applied.

```
python scripts/measure_unseen.py --reader                                     # both sets, as the page works
python scripts/measure_unseen.py                                              # both sets, rules alone
python scripts/measure_unseen.py --test-set data/unseen_clauses_fresh.csv     # one set
```

| First set (160 clauses) | 64 violations flagged | of these, called non-compliant | 32 risky flagged | Lawful clauses called non-compliant / sent for review, of 64 |
|---|---|---|---|---|
| Before the rules were widened (e6b6bac) | 21 | 17 | 13 | 0 / 1 |
| Rules widened (41899b8) | 36 | 31 | 16 | 1 / 5 |
| Wrong flags fixed (aed336b) | 36 | 31 | 16 | 0 / 1 |
| With the everyday-wording reader (8316051) | 50 | 31 | 18 | 0 / 2 |
| After the last fixes, with the reader (952e365) | 51 | 32 | 19 | 0 / 1 |

| Fresh set (80 clauses) | 24 violations flagged | of these, called non-compliant | 8 risky flagged | Lawful clauses called non-compliant / sent for review, of 48 |
|---|---|---|---|---|
| First score, rules alone (8316051) | 12 | 8 | 3 | 0 / 1 |
| First score, with the everyday-wording reader (8316051) | 17 | 8 | 4 | 0 / 2 |
| After the last fixes, with the reader (952e365) | 18 | 8 | 5 | 0 / 2 |

Now that they are published, these clauses are no longer unseen. A later version
of the rules needs new clauses for a fair score. Please do not edit the files: a
test checks that they have not changed. Record corrected labels in a new file.

## Review a label

Set `review_status` to `approved`, or correct the row and then approve it. Use
`reviewer_notes` for comments. Start with rows where `confidence` is `medium`:
`question_for_reviewer` says what is uncertain.

| Column | Meaning |
|---|---|
| `facts` | Facts about the parties that the answer depends on (JSON) |
| `expected_status` | `compliant` or `non_compliant` |
| `act`, `section` | The provision the finding should cite |
| `also_accept` | Other citations that count as right, as `Act:section`, separated by `;` |
| `applies_from` | Set when the provision is not yet in force |
| `law_source` | Page the law was checked against. Blank means it was not checked online |

## Choices made in this version

- The three DPDP Act rows are labelled as if the Act applied. Its main duties start
  on 13 May 2027.
- Tax rows cite the Income-tax Act, 2025, in force from 1 April 2026.
- Only the main section number is compared, so 12(5) matches 12.
- "Needs review" and "no rule" answers are counted separately, never as correct.
