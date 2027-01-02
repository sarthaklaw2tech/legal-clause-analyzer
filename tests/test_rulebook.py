import copy
import csv
import datetime
import json
from pathlib import Path

import pytest

from rulebook import engine
from rulebook import check_clause, check_contract, check_whole_contract, load_rules
from rulebook.engine import validate_rules

SMALL = {"supplier_size": "small"}


def ids(text, facts=None, as_of=None):
    return {f["rule_id"]: f["verdict"]
            for f in check_clause(text, facts, as_of=as_of)["findings"]}


# The three clauses the old keyword score got wrong.

def test_force_majeure_is_not_coercion():
    result = check_clause("Force majeure events shall excuse performance obligations")
    assert result["status"] == "no_issue_found"
    assert [f["section"] for f in result["findings"]] == ["56"]


def test_two_year_post_employment_non_compete_is_void():
    result = check_clause("The Employee shall not join or carry on any competing business "
                          "for two years after termination of employment.")
    assert result["status"] == "non_compliant"
    finding = result["findings"][0]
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
        assert "MSM-01" not in ids(clause, {"supplier_size": size})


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
    verdict = "non_compliant" if days_over else "no_issue_found"
    assert ids(clause, SMALL)["MSM-01"] == verdict


@pytest.mark.parametrize("clause", [
    "Either party may terminate this agreement with 90 days notice.",
    "The Licensee shall pay a monthly fee for 24 months.",
    "The Supplier shall deliver the goods within 120 days.",
    "The warranty lasts for 365 days.",
])
def test_other_periods_are_not_payment_periods(clause):
    assert "MSM-01" not in ids(clause, SMALL)


@pytest.mark.parametrize("clause, rule", [
    ("The Employee shall not, for a period of 2 years following cessation of employment, "
     "engage in any business competing with the Company.", "VAL-03"),
    ("During the term and for one year thereafter, the Consultant agrees not to compete "
     "with the Client.", "VAL-03"),
    ("The Employee shall not engage in any competing business during the term of employment.",
     "VAL-04"),
    ("The Distributor shall not deal in competing products.", "VAL-03"),
    ("Having sold the goodwill of the business, the Seller shall not carry on a similar "
     "business in Pune for three years after completion.", "VAL-05"),
])
def test_non_compete_variants(clause, rule):
    assert rule in ids(clause)


@pytest.mark.parametrize("clause", [
    "The Employee shall not disclose confidential information to any competitor after termination.",
    "Nothing in this agreement restrains the Employee from joining a competing business after termination.",
    "After termination the Employee is free to work and shall not be restrained from competing.",
])
def test_not_a_non_compete(clause):
    assert not {"VAL-03", "VAL-04", "VAL-05"} & ids(clause).keys()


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
    {"area": "tax"}, {"review": "fine"}, {"applies_when": {"msme": [True]}}, {"checks": []},
    {"checks": [{"type": "clause", "verdict": "risky", "all_of": ["x"]}]},
    {"checks": [{"type": "clause", "verdict": "needs_review"}]},
    {"checks": [{"type": "clause", "verdict": "needs_review", "all_of": ["("]}]},
    {"checks": [{"type": "missing"}]}, {"in_force_from": "May 2027"}, {"extra": 1},
])
def test_bad_rules_are_rejected(change):
    rule = copy.deepcopy(load_rules()[0])
    rule.update(change)
    with pytest.raises(ValueError):
        validate_rules([rule])


def test_every_rule_is_a_draft_with_a_source():
    rules = load_rules()
    assert len(rules) == 180  # the 129-rule list, force majeure, and 50 for common agreement clauses
    assert {r["review"] for r in rules} == {"not yet reviewed"}
    for rule in rules:
        assert rule["sources"] or rule["id"] in ("STD-01", "STD-02")


def test_unconfirmed_rules_never_say_non_compliant():
    clause = "The tenant waives the protection of the Rent Control Act."
    finding = check_clause(clause, {"agreement_type": "lease"})["findings"][0]
    assert (finding["rule_id"], finding["verdict"]) == ("LSE-14", "needs_review")
    assert finding["review"] == "not yet reviewed"
    assert any(note.startswith("UNCONFIRMED") for note in finding["assumptions"])


def test_future_duties_are_warnings_until_they_start():
    clause = "By signing, the user gives consent to use of their data for any purpose."
    before = check_clause(clause, as_of=datetime.date(2027, 5, 12))["findings"][0]
    after = check_clause(clause, as_of=datetime.date(2027, 5, 13))["findings"][0]
    assert (before["verdict"], after["verdict"]) == ("needs_review", "non_compliant")
    assert "This duty starts on 2027-05-13." in before["assumptions"]


def test_repealed_duty_stops():
    clause = "The Company is not liable for any leak of passwords."
    assert "ITA-01" in ids(clause, as_of=datetime.date(2027, 5, 12))
    assert "ITA-01" not in ids(clause, as_of=datetime.date(2027, 5, 13))


def test_sentences_are_read_separately():
    clause = "The fee is payable on delivery. Either party may terminate within 90 days."
    assert "MSM-01" not in ids(clause, SMALL)


LEASE = ["This lease of the flat is for a term of 3 years at a monthly rent of Rs. 20,000.",
         "The tenant pays a deposit of Rs. 60,000."]


def test_missing_terms():
    def missing(clauses, **facts):
        return {f["rule_id"] for f in check_whole_contract(clauses, facts)["missing"]}

    found = missing(LEASE, agreement_type="lease", state="Delhi")
    assert {"REG-01", "STA-01", "LSE-02", "STD-05"} <= found
    fixed = LEASE + ["This deed shall be registered, and the tenant shall pay the stamp duty.",
                     "Either side may end the lease with one month's written notice."]
    assert not {"REG-01", "STA-01", "LSE-02", "STD-05"} & missing(
        fixed, agreement_type="lease", state="Delhi")


def test_manual_checks_carry_the_state_stamp_rates():
    report = check_whole_contract(LEASE, {"agreement_type": "lease", "state": "Maharashtra"})
    manual = {f["rule_id"]: f for f in report["manual"]}
    assert "Art. 36A" in manual["STD-02"]["rates"]["lease"]
    assert "STD-04" in manual  # the deposit counts in Maharashtra


def test_missing_facts_are_listed_not_guessed():
    report = check_whole_contract(LEASE)
    assert "LSE-02" in report["facts_needed"]["agreement_type"]
    assert "LSE-02" not in {f["rule_id"] for f in report["missing"]}


def test_supplier_rules_stay_out_of_loans():
    clause = "Overdue sums carry interest at 2% per annum."
    assert "MSM-03" in ids(clause)
    assert "MSM-03" not in ids(clause, {"agreement_type": "loan"})


def test_manual_points_are_worded_as_checks_not_as_findings():
    report = check_whole_contract(["This lease is for 3 years."], {"agreement_type": "lease", "state": "Delhi"})
    assert report["manual"]
    for finding in report["manual"]:
        assert finding["finding"].startswith("Not tested. Check for this: ")


@pytest.mark.parametrize("clause, missing", [
    ("The Owner may cancel the tenancy when rent is in arrears for sixty days.", False),
    ("If the Lessee commits a breach, the Lessor may determine this lease.", False),
    ("The Lessee shall repair any breach of the wall by the end of the lease.", True),
])
def test_landlord_right_to_end_for_breach_is_read_in_plain_words(clause, missing):
    report = check_whole_contract([clause], {"agreement_type": "lease"})
    assert ("LSE-04" in [f["rule_id"] for f in report["missing"]]) is missing


def test_unless_clause_reads_the_whole_clause():
    assign = "The Designer assigns all copyright in the designs to the Client."
    assert "CPY-02" in ids(assign)
    assert "CPY-02" not in ids(assign + " This applies throughout the world.")


def test_patterns_are_compiled_once():
    # With more than 512 patterns, Python's own store overflows and the upload page becomes slow.
    check_clause("Salary is paid monthly.")
    before = engine._compiled.cache_info().misses
    check_clause("Salary is paid monthly.")
    assert engine._compiled.cache_info().misses == before


def test_second_reader_only_adds_reviews():
    clause = "Her oven must stay cold all over town until two summers have passed."
    hit = {"rule_id": "VAL-03", "finding": "A ban on competing after leaving.", "quote": "oven must stay cold"}
    result = check_clause(clause, reader=lambda text: [hit, hit, {**hit, "rule_id": "NO-SUCH"}])
    assert result["status"] == "needs_review" and len(result["findings"]) == 1
    assert result["findings"][0]["assumptions"][0] == engine.BY_MEANING
    assert result["findings"][0]["section"] == "27"
    assert result["findings"][0]["found_by"] == "meaning" and "suggestion" not in result["findings"][0]
    advised = check_clause(clause, reader=lambda text: [{**hit, "suggestion": "Delete it."}])["findings"][0]
    assert advised["suggestion"] == "Delete it."
    # The rule's own answer wins, and a rule that does not apply stays silent.
    plain = "After leaving service the Manager shall not work for a rival."
    assert check_clause(plain, reader=lambda text: [hit]) == check_clause(plain)
    lease = {**hit, "rule_id": "LSE-12"}
    assert not check_clause(clause, {"agreement_type": "loan"}, reader=lambda text: [lease])["findings"]
    assert not check_clause(clause, reader=lambda text: [lease])["findings"]


def test_every_rule_that_can_flag_has_a_suggestion():
    from rulebook import load_rules, load_suggestions
    suggestions = load_suggestions()
    can_flag = {r["id"] for r in load_rules() if any(c.get("verdict") != "no_issue_found" for c in r["checks"])}
    assert not can_flag - suggestions.keys(), "Add these to rulebook/suggestions.json"
    assert all(text.strip().endswith(".") for text in suggestions.values())


def test_each_item_of_a_list_is_read_alone():
    clause = ("The Agency promises that: (a) no penalties are pending against it; (b) it has all licences; "
              "(c) it has paid no bribe for this work.")
    assert "VAL-09" not in {f["rule_id"] for f in check_clause(clause)["findings"]}
    clause = ("The Manager shall not, after leaving service: (a) keep any papers; (b) use the Company's name; "
              "(c) work for a rival.")
    assert "VAL-03" in {f["rule_id"] for f in check_clause(clause)["findings"]}


def test_wordings():
    """Made-up clauses that say the same thing in many ways, and lawful ones that look alike."""
    rules, wrong = load_rules(), []
    with open(Path(__file__).with_name("wordings.csv"), encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            found = check_clause(row["clause_text"], json.loads(row["facts"]), rules,
                                 as_of=datetime.date(2027, 6, 1))["findings"]
            flagged = {f["rule_id"] for f in found if f["verdict"] != "no_issue_found"}
            if (row["rule_id"] not in flagged) if row["label"] == "problem" else flagged:
                wrong.append((row["rule_id"], sorted(flagged), row["clause_text"]))
    assert not wrong


def test_shared_word_lists_are_filled_in(tmp_path):
    rules = load_rules()
    assert "<<" not in json.dumps(rules)
    (tmp_path / "bad.json").write_text('[{"id": "X-01", "checks": ["<<no_such_list>>"]}]', encoding="utf-8")
    with pytest.raises(KeyError):
        load_rules(tmp_path)


def test_inr_is_read_as_rupees():
    clause = "The Vendor shall pay {} 50,000 for each day of delay."
    assert ids(clause.format("INR")) == ids(clause.format("Rs.")) != {}


def test_initials_in_a_name_do_not_end_the_sentence():
    clause = "The sole arbitrator shall be {}, brother of the Managing Director of the Company."
    assert ids(clause.format("Mr R. K. Mehta")) == ids(clause.format("Mr Mehta"))
    assert "ARB-02" in ids(clause.format("Mr R. K. Mehta"))


def test_words_far_apart_in_one_sentence_are_not_joined_into_a_problem():
    near = "The Employee shall not, after leaving the Company, join any competitor."
    filler = "as set out in the schedule and in the notes to the schedule and " * 12
    far = ("The Employee shall not smoke in the office, " + filler + "after leaving the Company, "
           + filler + "may join any competitor.")
    assert "VAL-03" in ids(near)
    assert "VAL-03" not in ids(far)


@pytest.mark.parametrize("text, banned", [
    ("The Executive hereby covenants and agrees with the Company that, for a period of twenty- "
    "four (24) months commencing from the date on which his employment under this Agreement "
    "comes to an end for any reason whatsoever, whether by resignation, retirement, dismissal "
    "or otherwise, he shall not, whether directly or indirectly, and whether on his own "
    "account or as a partner, director, shareholder, consultant, adviser, agent or employee "
    "of any other person, firm or body corporate, within the territory of India, engage in, "
    "be concerned with or be interested in any business which competes with the business of "
    "the Company. ", True),
    ("The Employee undertakes that upon the cessation of the employment for any cause, and in "
    "consideration of the salary, allowances, training and other benefits which the Employee "
    "has received from the Employer during the years of service, and having regard to the "
    "confidential nature of the knowledge gained, the Employee shall not for three years take "
    "up any employment, office or engagement of any description with any person who carries "
    "on a business in competition with the Employer. ", True),
    ("The Manager shall not, either alone or jointly with or on behalf of any other person, "
    "and whether as principal, agent, partner, shareholder, director, employee or consultant, "
    "engage in, carry on or be interested in any business that is the same as or similar to "
    "the business of the Company in any State in which the Company has an office, a branch, a "
    "warehouse or a dealer at the relevant time, for a period of one year from the date on "
    "which the Manager ceases to be employed. ", True),
    ("During the employment the Employee, who shall be entitled to the salary, allowances, "
    "leave and other benefits set out in the First Schedule as revised by the Company from "
    "year to year according to its policy, and who shall report to the head of the "
    "department, shall not work for any competitor of the Company. ", False),
])
def test_ban_on_competing_is_found_in_a_long_formal_sentence(text, banned):
    found = ids(text, {"agreement_type": "employment"})
    assert (found.get("VAL-03") == "non_compliant") is banned


@pytest.mark.parametrize("rule, clause, missing", [
    ("TDS-03", "The monthly rent shall be Rs. 20,000/- payable in advance.", False),
    ("TDS-03", "The tenant shall pay rent of ₹50,000 per month.", False),
    ("TDS-03", "The monthly rent is Rs. 60,000/- payable in advance.", True),
    ("TDS-03", "The monthly rent is Rs. 1,20,000.", True),
    ("TDS-03", "The monthly rent is Rs. 2.5 lakh.", True),
    ("TDS-03", "The monthly rent is Rs 150 per sq ft.", True),
    ("TDS-03", "The rent is as agreed. Late rent attracts a charge of Rs. 500 per month.", True),
    ("GST-01", "The rent is Rs. 20,000. The Tenant shall use the flat for residential purpose only.", False),
    ("GST-01", "The rent is Rs. 20,000. The Tenant shall use the flat only as a residence.", False),
    ("GST-01", "The rent is Rs. 20,000. The shop is not for residential use.", True),
    ("GST-01", "The rent is Rs. 20,000. It is let only for residential and office use.", True),
])
def test_rent_below_the_tax_limits_is_not_flagged(rule, clause, missing):
    facts = {"agreement_type": "lease", "foreign_party": False}
    assert (rule in {f["rule_id"] for f in check_whole_contract([clause], facts)["missing"]}) is missing


def test_an_indemnity_is_not_read_as_money_lent():
    def found(clause):
        return "IBC-04" in {f["rule_id"] for f in check_whole_contract([clause])["missing"]}
    assert not found("The Consultant shall indemnify the Company against all losses.")
    assert found("The Company gives the Vendor an advance payment of Rs. 10,00,000.")


def test_a_mutual_no_hire_term_after_the_contract_is_read():
    assert "VAL-17" in ids("For one year after it ends, neither party shall solicit the employees of the other.")
