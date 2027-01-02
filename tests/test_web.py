"""The upload page, tested over HTTP as a browser would use it."""
import base64
import http.client
import io
import json
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import quote

import docx
import pytest
from PIL import Image
from reportlab.pdfgen import canvas

from clause_review import local, online
from compliance_report import web
from test_compliance_report import SAMPLES, make_reports

sys.path.insert(0, str(Path(__file__).parent / "browser"))
import page_with_fake_ai as fake  # noqa: E402


@pytest.fixture(scope="module")
def port():
    server = web.make_server(0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_port
    server.shutdown()
    server.server_close()


def send(port, path, facts=None, body=b"", name="contract.docx", method="POST", **headers):
    connection = http.client.HTTPConnection(web.HOST, port, timeout=30)
    headers = {"X-Facts": quote(json.dumps(facts or {})), "X-File-Name": quote(name), **headers}
    connection.request(method, path, body, headers)
    response = connection.getresponse()
    return response, response.read()


def check(port, body, facts=None, name="contract.docx"):
    response, data = send(port, "/check", facts, body, name)
    return response.status, json.loads(data)


def scan(text=""):
    picture, file = io.BytesIO(), io.BytesIO()
    Image.new("RGB", (600, 850), "lightgrey").save(picture, "PNG")
    pdf = canvas.Canvas(file, pagesize=(600, 850))
    picture.seek(0)
    pdf.drawImage(canvas.ImageReader(picture), 0, 0, 600, 850)
    if text:
        pdf.showPage()
        pdf.drawString(72, 700, text)
    pdf.save()
    return file.getvalue()


@pytest.mark.parametrize("name, law", [
    ("sample_employment_agreement.docx", "Indian Contract Act, 1872, section 27"),
    ("sample_services_agreement.docx", None), ("sample_lease_deed.pdf", None), ("sample_loan_agreement.pdf", None)])
def test_samples_match_the_written_report(port, name, law):
    facts = make_reports.SAMPLES[name]
    status, page = check(port, (SAMPLES / name).read_bytes(), facts, name)
    report = web.build_report(SAMPLES / name, facts)
    assert status == 200
    assert [(p["name"], p["status"]) for p in page["parts"]] == [(p.name, p.status) for p in report.parts]
    assert len(page["missing"]) == len(report.missing) and len(page["manual"]) == len(report.manual)
    for f in [f for p in page["parts"] for f in p["findings"]] + page["missing"] + page["manual"]:
        assert f["law"] and f["reason"] and "ot yet reviewed" in f["rule"]
    if law:
        assert law in [f["law"] for p in page["parts"] for f in p["findings"] if p["status"] == "non_compliant"]
    word = docx.Document(io.BytesIO(base64.b64decode(page["report"])))
    assert word.paragraphs[0].text == "Compliance report: " + report.title


@pytest.mark.parametrize("body, message", [
    (scan(), "is a scan"), (b"hello", "not a PDF or a Word"), (b"PK\x03\x04broken", "damaged"),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest", "old Word"), (b"", "empty")])
def test_unreadable_files_are_explained(port, body, message):
    status, page = check(port, body, name="किराया deed.pdf")
    assert status == 422 and message in page["error"]
    assert message == "empty" or "किराया deed.pdf" in page["error"]


def test_a_partly_scanned_file_says_which_page_was_not_read(port):
    status, page = check(port, scan("1. The Buyer shall pay within 120 days."))
    assert status == 200 and "Page 1 is a scanned picture" in page["reading_notes"][0]


def test_a_large_file_is_refused(port, monkeypatch):
    monkeypatch.setattr(web, "MAX_BYTES", 3)
    assert "larger than" in check(port, b"four")[1]["error"]


def test_nothing_is_written_or_printed(port, monkeypatch, tmp_path, capfd):
    for module, name in ((tempfile, "mkstemp"), (tempfile, "NamedTemporaryFile"), (tempfile, "TemporaryDirectory")):
        monkeypatch.setattr(module, name, lambda *a, **k: pytest.fail("made a temporary file"))
    monkeypatch.chdir(tmp_path)
    assert check(port, (SAMPLES / "sample_lease_deed.pdf").read_bytes(), {"agreement_type": "lease"})[0] == 200
    assert not list(tmp_path.iterdir()) and capfd.readouterr() == ("", "")


def test_an_unexpected_failure_does_not_print_the_contract(port, monkeypatch, capfd):
    words = "SECRET" + " CLAUSE"

    def fail(*_):
        raise RuntimeError(words)
    monkeypatch.setattr(web, "build_report", fail)
    status, page = check(port, (SAMPLES / "sample_lease_deed.pdf").read_bytes())
    assert status == 500 and "no result" in page["error"]
    assert words not in page["error"] + "".join(capfd.readouterr())


def test_questions_follow_the_kind_of_agreement(port):
    def asked(**facts):
        return [q["fact"] for q in json.loads(send(port, "/questions", facts)[1])]
    assert asked()[:2] == ["agreement_type", "state"]
    assert "worker" in asked(agreement_type="employment") and "supplier_size" not in asked(agreement_type="employment")
    # An answered question stays on the page.
    assert "rbi_regulated_lender" in asked(agreement_type="loan", rbi_regulated_lender=True)


@pytest.mark.parametrize("facts", [{"state": "Atlantis"}, {"planet": "Mars"}, {"consumer": 1}, ["state"]])
def test_bad_answers_are_refused(port, facts):
    assert check(port, b"x", facts)[0] == 422


def test_a_refusal_arrives_while_a_big_file_is_still_being_sent(port, monkeypatch):
    big = b"x" * 5_000_000
    assert check(port, big, {"agreement_type": "made up"})[0] == 422
    assert send(port, "/nothing", {}, big)[0].status == 404
    assert send(port, "/check", {}, big, Origin="https://evil.example")[0].status == 403
    monkeypatch.setattr(web, "MAX_BYTES", 2_000_000)
    assert check(port, big)[0] == 422


def test_other_websites_cannot_use_it(port):
    assert send(port, "/", method="GET", Host="evil.example")[0].status == 403
    assert send(port, "/questions", Origin="https://evil.example")[0].status == 403
    assert send(port, "/questions", Origin=f"http://127.0.0.1:{port}")[0].status == 200
    assert web.HOST == "127.0.0.1"


def test_the_page_may_only_talk_to_this_computer(port):
    for path in web.FILES:
        response, body = send(port, path, method="GET")
        # Links that a person can click are fine. Nothing may be loaded or sent by the page itself.
        links = [b"https://ollama.com/download", b"https://platform.claude.com/"]
        rest = body
        for link in links:
            rest = rest.replace(link, b"")
        assert response.status == 200 and b"http://" not in rest and b"https://" not in rest
        assert "connect-src 'self'" in response.headers["Content-Security-Policy"]
        assert response.headers["Cache-Control"] == "no-store"
    assert send(port, "/../web.py", method="GET")[0].status == 404


def test_a_second_copy_uses_another_port(port):
    second = web.make_server(port)
    assert second.server_port != port
    second.server_close()


def test_a_sample_can_be_tried_in_one_step(port):
    response, body = send(port, "/samples", method="GET")
    offered = json.loads(body)
    assert response.status == 200 and {s["file"] for s in offered} == set(make_reports.SAMPLES)
    for s in offered:
        response, body = send(port, "/samples/" + s["file"], method="GET")
        assert response.status == 200 and body == (SAMPLES / s["file"]).read_bytes()
        assert {f: web.FACTS[f][int(i)] for f, i in s["answers"].items()} == make_reports.SAMPLES[s["file"]]
    for path in ("/samples/make_reports.py", "/samples/../README.md", "/samples/"):
        assert send(port, path, method="GET")[0].status == 404


def test_the_page_and_the_report_show_the_same_name(port):
    page = send(port, "/", method="GET")[1].decode()
    assert page.count(web.NAME) == 2
    assert web.NAME in (SAMPLES / "reports" / "loan_agreement_report.md").read_text(encoding="utf-8")


@pytest.fixture
def ai(monkeypatch):
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    before = local.ADDRESS, online.ADDRESS
    fake.FakeAI.has_model = True
    server = fake.start_fake()
    yield
    server.shutdown()
    server.server_close()
    local.ADDRESS, online.ADDRESS = before


def docx_text(data):
    document = docx.Document(io.BytesIO(data))
    return "\n".join([p.text for p in document.paragraphs] + [c.text for t in document.tables for r in t.rows for c in r.cells])


def ask(port, path, said, facts=None):
    response, body = send(port, path, facts, said if isinstance(said, bytes) else json.dumps(said).encode())
    return response.status, json.loads(body)


def test_ai_reads_a_clause_and_the_report_shows_it(port, ai):
    name = "sample_nda.docx"
    data = (web.SAMPLE_FOLDER / name).read_bytes()
    facts = web.SAMPLES[name]
    result = web.check(data, name, facts)
    at, part = next((i, p) for i, p in enumerate(result["parts"]) if p["name"].startswith("Clause 2."))
    assert part["laws"]
    status, read = ask(port, "/ai/read", {"engine": "local", "parts": [[part["name"], part["text"]]], "index": 0}, facts)
    assert status == 200 and read["finding"]["found_by"] == "ai" and read["finding"]["verdict"] == "non_compliant"
    assert read["finding"]["rule"].startswith("Found by AI. Not yet reviewed")
    answers = [read["answer"] if i == at else None for i in range(len(result["parts"]))]
    body = json.dumps({"who": "a pretend AI", "answers": answers}).encode() + b"\n" + data
    response, got = send(port, "/report", facts, body, name)
    text = docx_text(base64.b64decode(json.loads(got)["report"]))
    assert "read by an AI (a pretend AI)" in text and "The pretend AI objects to this." in text


def test_a_false_answer_cannot_get_into_the_report(port):
    """The report tests each answer again, so a made-up law does not pass."""
    name = "sample_nda.docx"
    data = (web.SAMPLE_FOLDER / name).read_bytes()
    made_up = {"verdict": "violation", "law": "XYZ-1", "words": "This Agreement", "reason": "MADE UP", "fix": ""}
    body = json.dumps({"who": "x", "answers": [made_up] * 20}).encode() + b"\n" + data
    response, got = send(port, "/report", web.SAMPLES[name], body, name)
    assert response.status == 200 and "MADE UP" not in docx_text(base64.b64decode(json.loads(got)["report"]))


@pytest.mark.parametrize("said", [b"not json", {}, {"engine": "local", "parts": [["a", "b"]], "index": 5}, {"engine": "local", "parts": 3, "index": 0}])
def test_a_broken_request_to_the_ai_is_refused(port, said):
    assert ask(port, "/ai/read", said)[0] == 422


def test_online_ai_without_a_key_sends_nothing(port):
    status, answer = ask(port, "/ai/read", {"engine": "online", "model": online.MODEL, "key": "", "parts": [["a", "b"]], "index": 0})
    assert status == 422 and "key" in answer["error"]


def test_ai_state(port, ai):
    response, body = send(port, "/ai", method="GET")
    state = json.loads(body)
    assert state["local"]["running"] and state["local"]["models"] == [local.MODEL]
    assert [m["id"] for m in state["online"]["models"]] == list(online.MODELS)
