"""What an AI may and may not put in front of the user. A pretend AI stands in for the models."""
import datetime
import json
import sys
from pathlib import Path

import pytest

from clause_review import Stopped, local, online
from clause_review.review import check_answer, find_words, settle, to_finding
from compliance_report.build import add_answer, build_report
from law_library import load

sys.path.insert(0, str(Path(__file__).parent / "browser"))
import page_with_fake_ai as fake  # noqa: E402

SAMPLES = Path(__file__).parents[1] / "samples"
LAWS = {p.id: p for p in load()}
TEXT = "4.1 The Company shall lend the Founder, who is a director, up to Rs. 1,00,00,000 without interest."
GOOD = {"verdict": "violation", "law": "CA-185", "words": "shall lend the Founder, who is a director",
        "reason": "A company may not lend to its director.", "fix": "Remove the loan."}


@pytest.fixture
def ai(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    before = local.ADDRESS, online.ADDRESS
    fake.FakeAI.has_model, fake.FakeAI.asked = True, []
    server = fake.start_fake()
    yield fake.FakeAI
    server.shutdown()
    server.server_close()
    local.ADDRESS, online.ADDRESS = before


def test_a_good_answer_is_kept():
    checked = check_answer(GOOD, TEXT, LAWS)
    assert checked["verdict"] == "violation" and checked["law"].id == "CA-185"


@pytest.mark.parametrize("change", [
    {"law": "CA-999"}, {"law": "section 185 of the Companies Act"}, {"law": ""},        # a law that was not given
    {"words": "shall give the Founder a car"}, {"words": ""}, {"words": "the"},          # words that the clause does not have
    {"verdict": "illegal"},
])
def test_an_answer_that_cannot_be_checked_is_not_a_finding(change):
    checked = check_answer({**GOOD, **change}, TEXT, LAWS)
    assert checked["verdict"] == "unclear" and to_finding(checked, datetime.date(2027, 1, 2)) is None


@pytest.mark.parametrize("answer", [None, [], "fine", {}])
def test_no_answer(answer):
    assert check_answer(answer, TEXT, LAWS)["verdict"] == "unclear"


def test_quote_may_differ_in_marks_and_may_skip_words():
    assert find_words("The Company  shall lend the founder who is a director", TEXT).startswith("The Company shall lend")
    assert find_words("The Company shall lend ... without interest", TEXT) == "The Company shall lend … without interest"


def test_a_law_that_has_not_started_makes_it_risky_only():
    checked = check_answer({**GOOD, "law": "DPDP-9"}, TEXT, LAWS)
    assert to_finding(checked, datetime.date(2027, 1, 2))["verdict"] == "needs_review"
    assert to_finding(checked, datetime.date(2027, 6, 1))["verdict"] == "non_compliant"


def test_a_law_that_needs_an_unknown_fact_makes_it_risky_only():
    checked = check_answer({**GOOD, "law": "MSME-16"}, TEXT, LAWS)
    today = datetime.date(2027, 1, 2)
    unknown = to_finding(checked, today, {})
    assert unknown["verdict"] == "needs_review" and unknown["depends_on"] == {"supplier_size": ["micro", "small"]}
    assert to_finding(checked, today, {"supplier_size": "small"})["verdict"] == "non_compliant"


def test_second_look_can_only_soften():
    checked = check_answer(GOOD, TEXT, LAWS)
    assert settle(checked, "forbidden") == settle(checked, None) == checked
    assert settle(checked, "allowed")["verdict"] == "risk"
    assert settle({**checked, "verdict": "risk"}, "allowed")["verdict"] == "fine"


def test_the_ai_cannot_clear_what_a_rule_found():
    report = build_report(SAMPLES / "sample_nda.docx", {"agreement_type": "nda"})
    part = next(p for p in report.parts if p.status == "non_compliant")
    add_answer(part, {"verdict": "fine", "law": "", "words": "", "reason": "No problem.", "fix": ""}, {}, report.as_of)
    assert part.status == "non_compliant" and part.ai["verdict"] == "fine"


def test_local(ai):
    bad = local.read_clause("Clause 1. Loan", TEXT.replace("4.1 ", ""), {})
    fine = local.read_clause("Clause 2. Notices", "Notices go to the address above.", {})
    assert (bad["verdict"], fine["verdict"]) == ("violation", "fine")
    pick, first, *_ = ai.asked
    assert "CA-185" in pick["format"]["properties"]["laws"]["items"]["enum"]
    assert first["options"]["temperature"] == 0 and "ICA-23" in first["format"]["properties"]["law"]["enum"]


def test_local_says_what_to_do_when_ollama_is_not_open(monkeypatch):
    monkeypatch.setattr(local, "ADDRESS", "http://127.0.0.1:9")
    assert local.state() == {"running": False, "models": []}
    with pytest.raises(Stopped, match="ollama.com"):
        local.read_clause("A", TEXT, {})


def test_online(ai):
    pytest.importorskip("anthropic")
    parts = [("Clause 1. Loan", "The Company shall lend money."), ("Clause 2. Notices", "Notices go by post.")]
    assert [online.read_clause(i, parts, {}, fake.KEY)["verdict"] for i in (0, 1)] == ["violation", "fine"]
    one, two = ai.asked
    assert one["system"] == two["system"]           # so that the second request costs less
    assert one["system"][-1]["cache_control"] == {"type": "ephemeral"}
    assert one["model"] == online.MODEL and one["fallbacks"] == "default"
    assert fake.KEY not in json.dumps(one)


def test_online_with_a_wrong_key(ai):
    pytest.importorskip("anthropic")
    with pytest.raises(Stopped, match="did not accept the key"):
        online.read_clause(0, [("A", TEXT)], {}, "wrong")


def test_online_needs_a_key():
    with pytest.raises(Stopped, match="key"):
        online.read_clause(0, [("A", TEXT)], {}, "")


def test_the_real_services_are_named_in_the_code():
    """Nothing in the surroundings may send a contract somewhere else."""
    assert local.ADDRESS == "http://127.0.0.1:11434"
    assert online.ADDRESS == "https://api.anthropic.com"
