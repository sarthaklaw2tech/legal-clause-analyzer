# More Accuracy Figures

The main figures are in the [README](../README.md#accuracy). This page says how
independent they are, and keeps the older measurements.

## The Unseen Clauses
How independent this is: 160 of the clauses were fixed before the rules were
widened, and 21 of their 64 violations were flagged then. Later, some kinds of
wrong flag and missed problem were described to the rule writer, without the
clauses, and fixed. The cleanest figure is therefore the first score of the 80
clauses added last: 17 of 24 violations flagged, and of 48 lawful clauses none
called non-compliant and 2 sent for review. Claude wrote both the clauses and the
rules, in separate sessions, and no label has had legal review. See
[data/TEST_CLAUSES.md](../data/TEST_CLAUSES.md) to run the measurement.

## Older Measurements
These figures come from clauses whose author also worked on the rules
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
on a real contract. See [meaning_reader/README.md](../meaning_reader/README.md) for
its limits and the other methods that were compared.

The test labels have not had legal review either.
