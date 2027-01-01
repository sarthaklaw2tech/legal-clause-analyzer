import datetime
import importlib.util
import subprocess
import sys
from pathlib import Path

import docx
import pytest

from compliance_report import build_report, save_report
from compliance_report.__main__ import main
from compliance_report.build import all_texts
from compliance_report.facts import LABELS, ask, parse
from contract_reader import Clause, Contract, read_contract
from rulebook.engine import FACTS

ROOT = Path(__file__).parent.parent
SAMPLES = ROOT / "samples"
AS_OF = datetime.date(2027, 1, 1)
OK = "no_issue_found"

spec = importlib.util.spec_from_file_location("make_reports", SAMPLES / "make_reports.py")
make_reports = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make_reports)


def sample(word, **changes):
    name = next(n for n in make_reports.SAMPLES if word in n)
    return build_report(SAMPLES / name, {**make_reports.SAMPLES[name], **changes}, AS_OF)


def contract(*texts, **more):
    return Contract("made_up.docx", clauses=[Clause(str(n), "", t, 1) for n, t in enumerate(texts, 1)], **more)


def markdown(report, tmp_path):
    return save_report(report, tmp_path / "r.md").read_text(encoding="utf-8")


def found(report):
    return {(f["where"].split(". ")[0], f["rule_id"], f["verdict"]) for p in report.parts for f in p.findings}


@pytest.mark.parametrize("word, findings, missing", [
    ("employment", {("Clause 7.1", "EMP-23", OK), ("Clause 7.1", "EMP-24", OK), ("Clause 3.1", "EMP-05", OK), ("Clause 3.1", "EMP-18", OK), ("Clause 3.2", "EMP-03", OK),
                    ("Clause 5.1", "VAL-16", OK), ("Clause 5.2", "CPY-04", OK),
                    ("Clause 6", "VAL-03", "non_compliant"), ("Clause 6", "VAL-17", "needs_review"),
                    ("Clause 8", "VAL-13", OK)},
     {"EMP-01", "STA-01", "COM-01"}),
    ("services", {("Clause 6.1", "ARB-13", OK), ("Clause 3.1", "MSM-01", OK), ("Clause 3.2", "TDS-06", OK), ("Clause 3.2", "GST-01", OK),
                  ("Clause 4", "VAL-16", OK), ("Clause 5", "CPY-02", "needs_review"),
                  ("Clause 6.1", "ARB-01", OK), ("Clause 6.2", "ARB-05", OK)},
     {"CPY-02", "CPY-03", "MSM-03", "STA-01", "STA-03", "STD-01", "COM-01"}),
    ("lease", {("Clause 1", "REG-01", OK), ("Clause 2", "GST-01", OK), ("Clause 2", "LSE-08", OK),
               ("Clause 4(iii)", "LSE-09", OK), ("Clause 4(iv)", "LSE-16", OK), ("Clause 5(i)", "LSE-11", OK),
               ("Clause 6", "LSE-02", OK), ("Clause 6", "LSE-04", OK), ("Clause 7", "STA-02", OK),
               ("Clause 8", "VAL-13", OK)},
     {"LSE-03", "TDS-03", "GST-03"}),
    ("loan", {("Clause 4.1(f)", "IBC-01", "needs_review"),  # found by meaning. Clause 1.1 must not repeat LOA-01
              ("Clause 3.1", "LOA-15", OK), ("Clause 3.3", "LOA-01", "non_compliant"), ("Clause 4.2", "LOA-17", OK),
              ("Clause 5.2", "VAL-13", OK)},
     {"LOA-05", "CCA-01", "IBC-04", "STA-02"}),
])
def test_samples(word, findings, missing):
    report = sample(word)
    assert found(report) == findings
    assert {f["rule_id"] for f in report.missing} == missing
    assert not report.facts_needed
    assert "STD-02" in {f["rule_id"] for f in report.manual}


def test_committed_reports_are_up_to_date(tmp_path):
    make_reports.make_reports(tmp_path)
    for path in tmp_path.glob("*.md"):
        assert path.read_text(encoding="utf-8") == (SAMPLES / "reports" / path.name).read_text(encoding="utf-8"), (
            "Run python samples/make_reports.py")


def test_parties_and_signatures_are_read():
    # Without them, the rules wrongly say that the parties and the place are missing.
    texts = all_texts(read_contract(SAMPLES / "sample_lease_deed.pdf"))
    assert any("Mr. Rohan Fakeerchand" in t for t in texts) and any("WITNESSES" in t for t in texts)
    assert not {"VAL-01", "STD-01"} & {f["rule_id"] for f in sample("lease").missing}


def test_unchecked_clause_is_never_shown_as_a_pass(tmp_path):
    text = markdown(sample("employment"), tmp_path)
    assert "| Clause 4. Leave | Not checked | - |" in text
    assert "This is not a pass" in text


def test_every_finding_says_it_is_not_reviewed(tmp_path):
    report = sample("services")
    text = markdown(report, tmp_path)
    count = sum(len(p.findings) for p in report.parts) + len(report.missing) + len(report.manual)
    assert text.count("Not yet reviewed. Source checked") == count
    assert "NOT YET REVIEWED" in text


def test_missing_fact_is_reported_and_limits_the_finding(tmp_path):
    clause = "The Buyer shall pay each invoice within 120 days."
    report = build_report(contract(clause), {"agreement_type": "supply"}, AS_OF)
    assert report.parts[0].status == "needs_review"
    text = markdown(report, tmp_path)
    assert "| Supplier's size (MSMED Act) | MISSING |" in text
    assert "Supplier's size (MSMED Act): micro or small. This fact was not given." in text


def test_reading_warnings_are_shown(tmp_path):
    assert "Page 1 is a scanned picture" in markdown(
        build_report(contract("Text.", warnings=["Page 1 is a scanned picture."]), {}, AS_OF), tmp_path)


def test_only_the_rate_for_this_agreement_type_is_shown(tmp_path):
    text = markdown(sample("lease"), tmp_path)
    assert "2% of average yearly rent" in text and "title deeds" not in text


def test_contract_text_cannot_change_the_layout(tmp_path):
    nasty = "<script>x</script> | *bold* [a](b) The Buyer shall pay within 120 days.\x07"
    report = build_report(contract(nasty), {"supplier_size": "small", "agreement_type": "supply"}, AS_OF)
    text = markdown(report, tmp_path)
    assert "&lt;script&gt;x&lt;/script&gt; \\| \\*bold\\* \\[a\\](b)" in text
    save_report(report, tmp_path / "r.docx")


def test_word_report_has_the_same_findings(tmp_path):
    d = docx.Document(save_report(sample("employment"), tmp_path / "sub" / "r.docx"))
    cells = [c.text for t in d.tables for row in t.rows for c in row.cells]
    assert "Indian Contract Act, 1872, section 27" in cells
    assert "Likely violation, check with a lawyer. Severity: Critical" in cells
    assert any("NOT YET REVIEWED" in p.text for p in d.paragraphs)


def test_a_violation_is_stated_as_settled_only_after_a_lawyer_approved_its_rule(tmp_path):
    report = sample("employment")
    assert "Violates the law" not in markdown(report, tmp_path)
    report.reviewed = 1
    for f in (f for p in report.parts for f in p.findings if f["verdict"] == "non_compliant"):
        f["review"] = "approved"
    text = markdown(report, tmp_path)
    assert "Violates the law. Severity: Critical" in text and "Likely violation" not in text


def test_every_fact_has_a_question():
    assert LABELS.keys() == FACTS.keys()


def test_questions_follow_the_answers():
    asked = []
    answers = {"What kind": ["9x", "4"], "In which State": ["maharashtra"], "RBI-regulated": ["maybe", "y"]}

    def read(_):
        replies = next((a for q, a in answers.items() if q in said[-1] or q in asked[-1]), [])
        return replies.pop(0) if replies else ""

    said = []

    def write(text):
        said.append(text)
        if text.endswith("?") or "?" in text:
            asked.append(text)

    facts = ask(all_texts(read_contract(SAMPLES / "sample_loan_agreement.pdf")), {"foreign_party": False}, AS_OF, read, write)
    assert facts == {"foreign_party": False, "agreement_type": "loan", "state": "Maharashtra", "rbi_regulated_lender": True}
    assert not any("Labour Codes" in q or "outside India" in q or "MSMED" in q for q in asked)


@pytest.mark.parametrize("fact, text, value", [
    ("consumer", "Y", True), ("consumer", "no", False), ("state", " tamil  nadu ", "Tamil Nadu"), ("supplier_size", "Micro", "micro")])
def test_parse(fact, text, value):
    assert parse(fact, text) == value


def test_one_command_writes_the_report(tmp_path):
    run = subprocess.run([sys.executable, "-m", "compliance_report", str(SAMPLES / "sample_services_agreement.docx"),
                          "--agreement-type", "services", "--state", "Delhi", "-o", str(tmp_path / "out.docx")],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", input="")
    assert run.returncode == 0, run.stderr
    assert "Facts still missing: Supplier's size (MSMED Act)" in run.stdout
    assert (tmp_path / "out.docx").exists()


@pytest.mark.parametrize("args, message", [
    (["nothing.pdf", "--no-questions"], "File not found"),
    (["nothing.pdf", "--state", "Atlantis"], "choose one of: Delhi"),
    (["nothing.pdf", "-o", "r.pdf"], "must end in .docx or .md"),
    (["a.docx", "-o", "a.docx"], "would replace the contract"),
])
def test_mistakes_are_explained(args, message, capsys):
    with pytest.raises(SystemExit) as stop:
        main(args)
    assert message in f"{stop.value}{capsys.readouterr().err}"


def test_unchecked_rows_of_a_schedule_are_one_part():
    rows = [Clause(str(n), "", f"Item {n}", 1, part="SCHEDULE A") for n in range(1, 30)]
    c = Contract("made_up.docx", clauses=[Clause("1", "", "Text.", 1), *rows])
    report = build_report(c, {}, AS_OF)
    assert [(p.name, p.status) for p in report.parts] == [("Clause 1", "not_covered"), ("SCHEDULE A (29 parts)", "not_covered")]
    assert report.parts[1].text.count("Item") == 29


def test_two_definitions_are_not_read_as_one_term():
    words = ['"Term" means the term of this Agreement', '"Laws" means laws that may be amended, modified or replaced from time to time']
    def status(heading):
        c = Contract("made_up.docx", clauses=[Clause("1", heading, "", 1), *[Clause("", "", w, 2, parent=0) for w in words]])
        return build_report(c, {}, AS_OF).parts[0].status
    assert status("Definitions") == "not_covered"
    c = contract("The Buyer shall pay each invoice within 120 days.")
    c.clauses[0].heading = "Definitions and payment"
    assert build_report(c, {"supplier_size": "small"}, AS_OF).parts[0].status == "non_compliant"


def test_a_repeated_number_is_left_out_of_the_name():
    c = Contract("made_up.docx", clauses=[Clause("7", "ARTICLE 7: FEES", "Text.", 1)])
    assert build_report(c, {}, AS_OF).parts[0].name == "Clause 7. FEES"


def test_a_long_clause_shows_the_words_that_matter():
    filler = "The parties will meet each month to talk about the work. " * 40
    report = build_report(contract(filler + "The Buyer shall pay each invoice within 120 days. " + filler),
                          {"supplier_size": "small"}, AS_OF)
    passage = report.parts[0].findings[0]["passage"]
    assert "within 120 days" in passage and passage.startswith("… ") and len(passage) < 600
