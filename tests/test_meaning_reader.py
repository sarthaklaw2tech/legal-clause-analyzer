import csv
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import meaning_reader.reader as reading
from compliance_report import build_report
from contract_reader import Clause, Contract
from meaning_reader import load_reader
from rulebook import check_clause, load_rules

ROOT = Path(__file__).parent.parent
AS_OF = datetime.date(2027, 1, 1)
TOPICS = json.loads(reading.TOPICS.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def reader():
    found, note = load_reader()
    assert found, note
    return found


class Sure:
    """Stands in for the model: it is sure of one topic for every sentence."""

    def __init__(self, topic):
        self.labels = ["ok:", topic]

    def probabilities(self, sentence):
        return [0.1, 0.9]


def fake(topic):
    return reading.Reader(Sure(topic), TOPICS, 0.5)


def rows(path):
    with open(ROOT / path, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def report(*texts, **facts):
    return build_report(Contract("made_up.docx", clauses=[Clause(str(n), "", t, 1) for n, t in enumerate(texts, 1)]),
                        facts, AS_OF)


def test_topics_point_at_rules_that_exist():
    ids = {r["id"] for r in load_rules()}
    for name, topic in TOPICS.items():
        assert topic["rules"] and topic["finding"] and topic["suggestion"], name
        assert {*topic["rules"], *topic.get("same_as", [])} <= ids, name


def test_model_knows_every_topic(reader):
    assert {label for label in reader._labels if not label.startswith("ok:")} == set(TOPICS)


def test_everyday_wording_is_found_and_its_opposite_is_not(reader):
    lease = {"agreement_type": "lease"}
    bad = check_clause("The owner can walk into the flat whenever he likes, and need not call first.", lease, reader=reader)
    assert [(f["rule_id"], f["verdict"]) for f in bad["findings"] if f["verdict"] != "no_issue_found"] == [("LSE-10", "needs_review")]
    good = check_clause("The owner will call two days before he visits the flat.", lease, reader=reader)
    assert good["status"] not in ("needs_review", "non_compliant")


def test_same_answer_on_every_computer(reader):
    # Fixed values from training. A wrong word cutter or a damaged file would change them.
    for sentence, topic, sure in json.loads((Path(__file__).with_name("meaning_reader_values.json")).read_text(encoding="utf-8")):
        name, value = reader.best(sentence)
        assert name == topic and value == pytest.approx(sure, abs=0.01), sentence


def test_test_clauses_are_not_in_the_training_examples():
    plain = lambda text: " ".join(text.lower().split())  # noqa: E731
    learned = {plain(r["text"]) for r in rows("meaning_reader/training/examples.csv")}
    learned |= {plain(r["clause_text"]) for r in rows("tests/wordings.csv")}
    assert not learned & {plain(r["text"]) for r in rows("data/everyday_clauses.csv")}


def test_sentences():
    text = "1. Rent is Rs. 5,000 a month. (a) The tenant pays by the fifth; the owner gives a receipt.\nShort line\n(iv) Mr. Rao signs for the owner."
    assert reading.sentences(text) == ["Rent is Rs. 5,000 a month.", "The tenant pays by the fifth;", "the owner gives a receipt.",
                                       "Mr. Rao signs for the owner."]
    assert reading.sentences("NOW, THEREFORE, the parties agree as follows:\nThe tenant pays rent each month.") == ["The tenant pays rent each month."]


@pytest.mark.parametrize("text, flagged", [
    ("Your bill is settled in thirty days from the day we get the goods.", False),
    ("Your bill is settled in ninety days from the day we get the goods.", True),
    ("Your bill is settled ten days after we receive money from our client.", True),
    ("Your bill is settled when we feel like it.", True),
])
def test_times_within_the_legal_limit_are_not_flagged(text, flagged):
    assert bool(fake("slow_payment")(text)) is flagged


def test_pay_day_before_the_seventh_is_not_flagged():
    assert not fake("late_salary")("Pay reaches you by the 5th of the next month.")
    assert fake("late_salary")("Pay reaches you by the 20th of the next month.")


def test_what_a_rule_passed_is_not_flagged_again():
    delhi = "The Delhi Court will have the sole jurisdiction to decide any dispute between the parties."
    status = lambda text: {f["rule_id"]: f["verdict"] for f in check_clause(text, {}, reader=fake("no_court"))["findings"]}  # noqa: E731
    assert status(delhi) == {"VAL-13": "no_issue_found"}
    other = fake("no_court")
    hit = other("My word settles every quarrel between us.")
    both = check_clause(delhi + " My word settles every quarrel between us.", {}, reader=lambda _: hit)["findings"]
    assert {f["rule_id"]: f["verdict"] for f in both} == {"VAL-07": "needs_review", "VAL-13": "no_issue_found"}


def test_one_finding_for_each_problem():
    worker = {"agreement_type": "employment", "worker": True}
    reader = fake("long_hours")
    both = check_clause("You toil from dawn until the stars are out.", worker, as_of=AS_OF, reader=reader)["findings"]
    assert {f["rule_id"] for f in both} == {"EMP-14", "EMP-15"}
    assert len(reader.tidy(both)) == 1
    own = {"rule_id": "EMP-15", "finding": "There is no weekly day off."}
    assert reader.tidy([own, *both]) == [own]


def test_report_shows_the_finding_as_a_review_with_its_law(monkeypatch):
    monkeypatch.setattr("compliance_report.build.load_reader", lambda: (fake("landlord_entry"), "On."))
    part = report("Expect him in your kitchen some mornings.", agreement_type="lease").parts[0]
    (f,) = part.findings
    assert part.status == "needs_review" == f["verdict"] and f["found_by"] == "meaning"
    assert f["act"] == "Transfer of Property Act, 1882" and f["suggestion"] == TOPICS["landlord_entry"]["suggestion"]
    assert f["quote"] == "Expect him in your kitchen some mornings."


@pytest.mark.parametrize("broken, words", [("numpy", "numpy package"), ("files", "missing or damaged")])
def test_report_works_without_the_reader(monkeypatch, tmp_path, broken, words):
    if broken == "numpy":
        monkeypatch.setitem(sys.modules, "numpy", None)
        monkeypatch.delitem(sys.modules, "meaning_reader.network", raising=False)
    else:
        monkeypatch.setattr(reading, "MODEL", tmp_path)
    load_reader.cache_clear()
    try:
        result = report("The Employee shall not work for a competitor for two years after leaving.", agreement_type="employment")
    finally:
        monkeypatch.undo()
        load_reader.cache_clear()
    assert result.meaning_reader["state"] == "off" and words in result.meaning_reader["note"]
    assert result.parts[0].status == "non_compliant"


def test_numpy_runs_on_one_thread():
    """With more, two contracts checked at once stall each other for minutes."""
    code = "import os, meaning_reader.network; print(os.environ['OPENBLAS_NUM_THREADS'])"
    env = {k: v for k, v in os.environ.items() if k != "OPENBLAS_NUM_THREADS"}
    result = subprocess.run([sys.executable, "-c", code], cwd=Path(__file__).resolve().parents[1],
                            env=env, capture_output=True, text=True, check=True)
    assert result.stdout.strip() == "1"
