import copy

import pytest

from rulebook import check_clause, check_contract, load_rules
from rulebook.engine import validate_rules

SMALL = {"supplier_size": "small"}


def ids(text, facts=None):
    return {f["rule_id"]: f["verdict"] for f in check_clause(text, facts)["findings"]}


# The three clauses the old keyword score got wrong.

def test_force_majeure_is_not_coercion():
    result = check_clause("Force majeure events shall excuse performance obligations")
    assert result["status"] == "no_issue_found"
    assert [f["section"] for f in result["findings"]] == ["56"]


def test_two_year_post_employment_non_compete_is_void():
    result = check_clause("The Employee shall not join or carry on any competing business "
                          "for two years after termination of employment.")
    assert result["status"] == "non_compliant"
    finding, = result["findings"]
    assert (finding["act"], finding["section"]) == ("Indian Contract Act, 1872", "27")


def test_120_day_payment_to_small_supplier():
    result = check_clause("The Buyer shall pay each invoice within 120 days of receipt.", SMALL)
    assert result["status"] == "non_compliant"
    assert result["findings"][0]["section"] == "15"
    assert "120 days" in result["findings"][0]["evidence"][0]


# Who the parties are changes the answer.

def test_payment_rule_depends_on_supplier_size():
    clause = "The Buyer shall pay each invoice within 120 days of receipt."
    unknown = check_clause(clause)
    assert unknown["status"] == "needs_review"
    assert unknown["findings"][0]["depends_on"] == {"supplier_size": ["micro", "small"]}
    for size in ("medium", "large"):
        assert check_clause(clause, {"supplier_size": size})["status"] == "not_covered"


def test_consumer_rule_only_for_consumer_contracts():
    clause = "The Company may terminate this agreement at its sole discretion without any reason."
    assert ids(clause, {"consumer": True}) == {"CPA-2-46-TERMINATION": "needs_review"}
    assert ids(clause, {"consumer": False}) == {}


@pytest.mark.parametrize("clause, days_over", [
    ("Payment shall be made within 45 days of acceptance.", False),
    ("Payment shall be made within 46 days of acceptance.", True),
    ("Payment terms: net 90 days.", True),
    ("Invoices are payable 60 days after delivery.", True),
    ("The credit period shall be ninety (90) days.", True),
    ("Within one hundred and twenty days of the invoice, the Buyer shall pay the Supplier.", True),
    ("The Buyer shall pay within three months of delivery.", True),
    ("The Buyer shall pay within thirty (30) business days.", False),
    ("Payment will be released 90 days from the date of invoice.", True),
    ("All bills shall be cleared within 120 days.", True),
    ("The Supplier allows the Buyer 120 days' credit.", True),
    ("The Buyer shall pay within 120 (one hundred twenty) days.", True),
    ("Payment shall be made no later than the 120th day.", True),
    ("The Buyer shall pay 50% within 10 days and the balance within 90 days.", True),
])
def test_payment_periods(clause, days_over):
    expected = ({"MSMED-15-OVER-45-DAYS": "non_compliant"} if days_over
                else {"MSMED-15-WITHIN-45-DAYS": "no_issue_found"})
    assert ids(clause, SMALL) == expected


@pytest.mark.parametrize("clause", [
    "Either party may terminate this agreement with 90 days notice.",
    "The Licensee shall pay a monthly fee for 24 months.",
    "The Supplier shall deliver the goods within 120 days.",
    "The warranty lasts for 365 days.",
])
def test_other_periods_are_not_payment_periods(clause):
    assert ids(clause, SMALL) == {}


@pytest.mark.parametrize("clause, rule", [
    ("The Employee shall not, for a period of 2 years following cessation of employment, "
     "engage in any business competing with the Company.", "ICA-27-AFTER-TERM"),
    ("During the term and for one year thereafter, the Consultant agrees not to compete "
     "with the Client.", "ICA-27-AFTER-TERM"),
    ("The Employee shall not engage in any competing business during the term of employment.",
     "ICA-27-DURING-TERM"),
    ("The Distributor shall not deal in competing products.", "ICA-27-PERIOD-UNCLEAR"),
    ("Having sold the goodwill of the business, the Seller shall not carry on a similar "
     "business in Pune for three years after completion.", "ICA-27-GOODWILL"),
])
def test_non_compete_variants(clause, rule):
    assert list(ids(clause)) == [rule]


@pytest.mark.parametrize("clause", [
    "The Employee shall not disclose confidential information to any competitor after termination.",
    "Nothing in this agreement restrains the Employee from joining a competing business after termination.",
    "After termination the Employee is free to work and shall not be restrained from competing.",
])
def test_not_a_non_compete(clause):
    assert ids(clause) == {}


def test_other_rules():
    assert ids("No interest shall be payable on delayed payments.", SMALL) == {
        "MSMED-16-INTEREST-WAIVED": "non_compliant"}
    assert ids("No suit shall be brought after six months from the date of breach.") == {
        "ICA-28-SHORT-TIME-LIMIT": "non_compliant"}
    assert ids("On breach the Vendor shall pay a penalty of Rs 5,00,000.") == {
        "ICA-74-FIXED-SUM": "needs_review"}


def test_uncovered_clause_is_not_a_pass():
    assert check_clause("The headings are for convenience only.") == {
        "status": "not_covered", "findings": []}


def test_contract_keeps_clause_order_and_rejects_a_string():
    clauses = ["Headings are for convenience.", "Acts of God excuse delay."]
    assert [r["status"] for r in check_contract(clauses)] == ["not_covered", "no_issue_found"]
    with pytest.raises(TypeError):
        check_contract("one clause")


def test_bad_facts_are_rejected():
    with pytest.raises(ValueError):
        check_clause("x", {"msme": True})
    with pytest.raises(ValueError):
        check_clause("x", {"supplier_size": "tiny"})


@pytest.mark.parametrize("change", [
    {"area": "tax"}, {"verdict": "risky"}, {"applies_when": {"msme": [True]}},
    {"match": {}}, {"match": {"all_of": ["("]}}, {"extra": 1},
])
def test_bad_rules_are_rejected(change):
    rule = copy.deepcopy(load_rules()[0])
    rule.update(change)
    with pytest.raises(ValueError):
        validate_rules([rule])
