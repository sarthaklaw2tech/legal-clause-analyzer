# Accuracy

The [README](../README.md#accuracy) gives the main figures. This page has all of
them, says how independent they are, and keeps the older measurements.

## The AI That Reads Each Clause
The free AI was tested on whole made-up contracts with problems planted in them. Each row
was scored the first time the AI read that contract, and the software was changed between the two:

| Contract, on first reading | Planted problems flagged | Fair clauses wrongly flagged |
|---|---|---|
| Distribution agreement, 22 clauses | 7 of 9 (8 of 9 with the rules) | 3 of 13 |
| Consultancy agreement, 20 clauses, after the change | 8 of 8 | 1 of 12 (2 of 12 with the rules) |
| The same consultancy agreement, fixed rules only | 2 of 8 | 1 of 12 |

After the distribution agreement, the AI was also asked to pick laws by itself, and a law
that depends on an unknown fact could no longer make a clause a likely violation. The
consultancy agreement was written before that change. Its first run was stopped after four
clauses to make the software faster, with no change to the results of those four. The second
run is the one above.

**These are small numbers, and real contracts are harder.** Claude wrote the contracts, the
law library and the software. The problems are clear ones, and no lawyer has checked the
labels. The AI was not tested on real contracts, and the online AI was not measured at all:
it was only run against a pretend service.

The three made-up company contracts in `samples/` were used while building. On those the
earlier tool flagged 9 of the 20 planted problems. The shareholders' agreement was read twice
more at the end, on the page. All 8 of its planted problems were flagged both times, 7 of them
as likely violations. The AI also called 3 of its 6 fair clauses risky the first time and 2 the
second, and none a likely violation. So expect some fair clauses among the risky ones, and
small differences when the same contract is read again.

The rest of this page is about the fixed rules and the everyday-wording reader, without the AI.

## Main Figures
The fairest figures come from 240 invented clauses that the rule writers did not
see. They cover employment, services, lease and loan agreements, half in formal
and half in everyday wording. "Flagged" means `non_compliant` or `needs_review`.
These results use the rules and the everyday-wording reader together, as the page
and the report do (version 952e365, 2 January 2027, and the same after the later fixes):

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

## Real Documents
**On real documents, expect many wrong flags.** Real clauses are longer. Each row
below is a set of documents that government bodies publish online, scored the first
time the checker saw them. The faults found in one set were fixed before the next:

| Government documents, on first sight | Findings that look fair | "Non-compliant" findings that look fair |
|---|---|---|
| 4 forms and tenders (version e6e7c86) | 15 of 27 | 1 of 6 |
| 4 other forms and tenders (version f869040) | 6 of 14 | 0 of 1 |

So on real documents only about half of the findings were fair, and a
"non-compliant" result ("Likely violation" on the page) needs as much checking as
any other. Claude judged which findings look fair, and no lawyer has checked that.
The table does not show how many real problems were missed.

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
