"""The stored laws, and how a clause is matched to them."""
import json
import re
import sys
from pathlib import Path

import pytest

from law_library import always, load, matching
from law_library.library import ALWAYS_FOR, HERE

sys.path.insert(0, str(Path(__file__).parents[1] / "samples"))
from company_contracts import CONTRACTS, PROBLEMS  # noqa: E402

TOPICS = json.loads((HERE / "topics.json").read_text("utf-8"))


def test_every_entry_is_complete_and_has_its_own_id():
    laws = load()
    assert len({p.id for p in laws}) == len(laws) > 150
    for p in laws:
        assert p.says.endswith(".") and len(p.says.split()) >= 8, p.id
        assert p.url.startswith("https://"), p.id
        assert p.topics and set(p.topics) <= set(TOPICS), p.id


def test_every_topic_leads_to_a_law():
    assert set(TOPICS) - {t for p in load() for t in p.topics} == set()


def test_name_reads_well():
    names = {p.id: p.name for p in load()}
    assert names["CA-173"] == "Companies Act, 2013, section 173"
    assert all(not re.search(r"section (?:Art|Sched|NDI)", n) for n in names.values())


# What each planted problem in the sample contracts breaks. The right law must be among the first six.
RIGHT = {
    "sample_nda.docx": {3: "ICA-23", 4: "DPDP-4-6", 6: "ICA-27", 9: "ICA-74", 10: "ICA-28"},
    "sample_shareholders_agreement.docx": {1: "CA-42", 2: "CA-173", 5: "CA-188", 6: "CA-185", 8: "CA-68", 9: "CA-166",
                                           12: "CA-241-245", 13: "ARB-11"},
    "sample_software_agreement.docx": {2: "CPY-19", 3: "PAT-140", 4: "MSME-2(b)", 8: "DPDP-9", 9: "ITA-70B",
                                       10: "COMP-3(4)", 13: "IBC-14"},
}


@pytest.mark.parametrize("contract", CONTRACTS, ids=lambda c: c[0])
def test_the_right_law_is_found_for_each_planted_problem(contract):
    name, _, _, clauses = contract
    assert set(RIGHT[name]) == set(PROBLEMS[name])
    for number, law in RIGHT[name].items():
        heading, paragraphs = clauses[number - 1]
        assert law in [p.id for p in matching(heading, "\n".join(paragraphs), {}, limit=6)], heading


def test_facts_rule_a_law_out_but_an_unknown_fact_does_not():
    text = "The Customer shall pay each invoice within 120 days."
    found = lambda facts: {p.id for p in matching("Payment", text, facts)}  # noqa: E731
    assert "MSME-2(b)" in found({}) & found({"supplier_size": "small"})
    assert "MSME-2(b)" not in found({"supplier_size": "large"})


def test_an_unrelated_sentence_gets_no_law():
    assert matching("", "The sky was clear and the birds sang.", {}) == []


def test_laws_that_are_always_given_exist():
    for kind in [None, *ALWAYS_FOR]:
        assert len(always({"agreement_type": kind})) >= 5
