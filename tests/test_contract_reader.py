import re
import sys
from pathlib import Path

import docx
import pytest
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from contract_reader import ContractReadError, ScannedPdfError, read_contract  # noqa: E402
from contract_reader.model import Line  # noqa: E402
from contract_reader.splitter import split_lines  # noqa: E402

SAMPLES = ROOT / "samples"
PDF = SAMPLES / "sample_leave_and_licence.pdf"
DOCX = SAMPLES / "sample_services_agreement.docx"


def rows(contract, part="main"):
    """(number, heading, first words) of every clause in one part."""
    return [(c.number, c.heading, " ".join(c.text.split()[:4])) for c in contract.clauses if c.part == part]


def split(*texts, **kw):
    return split_lines([Line(t, **kw) for t in texts])


def numbers(contract, part="main"):
    return [c.number for c in contract.clauses if c.part == part]


def words(text):
    return sorted(re.findall(r"\w+", text))


# ---- the two samples -------------------------------------------------------

def test_sample_pdf():
    c = read_contract(PDF)
    assert c.title == "LEAVE AND LICENCE AGREEMENT"
    assert rows(c, "parties") == [("1", "", "Mr. Aarav Sampleson, aged"), ("2", "", "Ms. Diya Testwala, aged")]
    assert rows(c, "recitals") == [("A", "", "The Licensor is the"), ("B", "", "The Licensee has asked")]
    assert rows(c) == [
        ("1", "LICENCE PERIOD", ""),
        ("1.1", "", "The Licensor grants the"),
        ("1.2", "", "The period may be"),
        ("2", "LICENCE FEE AND DEPOSIT", ""),
        ("2.1", "", "The Licensee shall pay"),
        ("2.2", "", "The Licensee has paid"),
        ("2.2(a)", "", "unpaid licence fee;"),
        ("2.2(b)", "", "unpaid charges for:"),
        ("2.2(b)(i)", "", "electricity; and"),
        ("2.2(b)(ii)", "", "piped gas; and"),
        ("2.2(c)", "", "the cost of repairing"),
        ("3", "USE OF THE PREMISES", "The Licensee shall use"),
        ("4", "Maintenance", "The Licensor shall carry"),
        ("5", "Inspection", "The Licensor may inspect"),
        ("5A", "Parking", "The Licensee may use"),
        ("6", "TERMINATION", ""),
        ("6.1", "", "Either party may end"),
        ("6.2", "", "The Licensor may end"),
        ("7", "GOVERNING LAW AND JURISDICTION", "This agreement is governed"),
    ]
    assert rows(c, "THE SCHEDULE ABOVE REFERRED TO") == [
        ("", "THE SCHEDULE ABOVE REFERRED TO", "Flat No. 00, Second")]
    assert c.closing.startswith("IN WITNESS WHEREOF")
    assert c.warnings == []


def test_sample_docx():
    c = read_contract(DOCX)
    assert c.title == "SERVICES AGREEMENT"
    assert numbers(c, "recitals") == ["(A)", "(B)"]
    assert rows(c) == [
        ("1", "Definitions", ""),
        ("1.1", "", "“Deliverables” means the software"),
        ("1.2", "", "“Fees” means the amounts"),
        ("2", "Services", ""),
        ("2.1", "", "The Service Provider shall"),
        ("2.2", "", "The Service Provider shall:"),
        ("2.2(a)", "", "use suitably qualified staff;"),
        ("2.2(b)", "", "follow the Client’s written"),
        ("2.2(b)(i)", "", "information security; and"),
        ("2.2(b)(ii)", "", "conduct at the workplace;"),
        ("2.2(c)", "", "report progress every week."),
        ("3", "Fees and Taxes", ""),
        ("3.1", "", "The Client shall pay"),
        ("3.2", "", "The Fees do not"),
        ("4", "Confidentiality", "Each party shall keep"),
        ("5", "Intellectual Property", "On full payment of"),
        ("6", "Dispute Resolution", ""),
        ("6.1", "", "Disputes shall be referred"),
        ("6.2", "", "The seat of arbitration"),
    ]
    assert numbers(c, "ANNEXURE A") == ["", "1", "2"]
    assert c.warnings == []


def test_sample_employment_agreement():
    c = read_contract(SAMPLES / "sample_employment_agreement.docx")
    assert [(n, h) for n, h, _ in rows(c)] == [
        ("1", "Appointment and Probation"), ("1.1", ""), ("1.2", ""), ("2", "Place and Hours of Work"),
        ("3", "Remuneration"), ("3.1", ""), ("3.2", ""), ("4", "Leave"),
        ("5", "Confidentiality and Inventions"), ("5.1", ""), ("5.2", ""),
        ("6", "Restrictive Covenants"), ("6(a)", ""), ("6(b)", ""), ("6(c)", ""),
        ("7", "Termination"), ("7.1", ""), ("7.2", ""), ("7.2(i)", ""), ("7.2(ii)", ""), ("7.2(iii)", ""),
        ("7.3", ""), ("8", "Governing Law")]
    assert c.clauses[5].text.endswith("and\nprofessional tax.")  # bullets stay in clause 3.1
    annexure = c.clauses[-1]
    assert annexure.part == "ANNEXURE 1 – SALARY" and "Basic salary | 40,000" in annexure.text
    assert c.warnings == []


def test_sample_lease_deed():
    c = read_contract(SAMPLES / "sample_lease_deed.pdf")
    assert [x.text[:12] for x in c.clauses if x.part == "recitals"] == ["WHEREAS the ", "AND WHEREAS "]
    assert numbers(c) == ["1", "2", "3", "4", "4(i)", "4(ii)", "4(iii)", "4(iv)", "5", "5(i)", "5(ii)", "6", "7", "8"]
    assert c.clauses[5].heading == "THE LESSEE COVENANTS WITH THE LESSOR AS FOLLOWS"
    assert numbers(c, "SCHEDULE OF PROPERTY") == [""]
    assert c.clauses[-1].text.endswith("West: Open land")
    assert c.closing.startswith("IN WITNESS WHEREOF") and c.closing.endswith("LESSEE")  # witnesses 1 and 2 are not clauses
    assert "\n" not in c.preamble.split("NOW THIS DEED")[0].strip()
    assert c.warnings == []


def test_sample_loan_agreement():
    c = read_contract(SAMPLES / "sample_loan_agreement.pdf")
    assert [(n, h) for n, h, _ in rows(c) if "(" not in n] == [
        ("ARTICLE 1", "DEFINITIONS AND INTERPRETATION"), ("1.1", "Definitions"), ("1.2", "Interpretation"),
        ("ARTICLE 2", "THE LOAN"), ("2.1", "Amount"), ("2.2", "Purpose"), ("2.3", "Conditions"),
        ("ARTICLE 3", "INTEREST AND REPAYMENT"), ("3.1", "Interest"), ("3.2", "Repayment"), ("3.3", "Default Interest"),
        ("ARTICLE 4", "EVENTS OF DEFAULT"), ("4.1", ""), ("4.2", ""),
        ("ARTICLE 5", "MISCELLANEOUS"), ("5.1", "Notices"), ("5.2", "Governing law")]
    assert [n for n in numbers(c) if "(" in n] == [f"2.3({x})" for x in "abc"] + [f"4.1({x})" for x in "abcdefghij"]
    assert "2 31 May 2027 25,00,000" in next(x.text for x in c.clauses if x.number == "3.2")
    assert c.warnings == []


@pytest.mark.parametrize("name", ["leave_and_licence", "lease_deed", "loan_agreement"])
def test_sample_pdf_loses_no_words(name):
    """Every word of the PDF ends up in the result or in the list of removed lines."""
    import pdfplumber
    path = SAMPLES / f"sample_{name}.pdf"
    with pdfplumber.open(path) as pdf:
        before = "\n".join(p.extract_text() for p in pdf.pages)
    c = read_contract(path)
    after = [c.title, c.preamble, c.closing] + [r.split(": ", 1)[1] for r in c.removed]
    after += [f"{x.label} {x.heading} {x.text}" for x in c.clauses]
    assert words("\n".join(after)) == words(before)


def test_plain_list_for_the_rules_engine():
    c = read_contract(PDF)
    texts = c.clause_texts()
    assert len(texts) == 8
    assert texts[1].startswith("LICENCE FEE AND DEPOSIT\n2.1 The Licensee shall pay")
    assert "(ii) piped gas; and\n(c) the cost of repairing" in texts[1]
    assert len(c.clause_texts(part=None)) == 13
    assert c.clauses[c.clauses[12].parent].number == "2.2(b)"


# ---- files that can't be read ----------------------------------------------

@pytest.fixture
def picture(tmp_path):
    path = tmp_path / "page.png"
    Image.new("RGB", (600, 850), "lightgrey").save(path)
    return str(path)


def test_scanned_pdf_says_so(tmp_path, picture):
    path = tmp_path / "scan.pdf"
    pdf = canvas.Canvas(str(path), pagesize=A4)
    for _ in range(2):
        pdf.drawImage(picture, 0, 0, *A4)
        pdf.drawString(50, 20, "Scanned with CamScanner")
        pdf.showPage()
    pdf.save()
    with pytest.raises(ScannedPdfError, match="is a scan.*OCR"):
        read_contract(path)


def test_partly_scanned_pdf_names_the_page(tmp_path, picture):
    """Common in India: page 1 is a scanned stamp paper and the rest is typed."""
    path = tmp_path / "stamp.pdf"
    pdf = canvas.Canvas(str(path), pagesize=A4)
    pdf.drawImage(picture, 0, 0, *A4)
    pdf.showPage()
    pdf.drawString(72, 700, "1. TERM")
    pdf.drawString(72, 680, "This agreement lasts for one year.")
    pdf.save()
    c = read_contract(path)
    assert rows(c) == [("1", "TERM", "This agreement lasts for")]
    assert c.warnings == ["Page 1 is a scanned picture. Anything written there is missing from the clause list."]


def test_password_pdf(tmp_path):
    path = tmp_path / "locked.pdf"
    pdf = canvas.Canvas(str(path), encrypt=StandardEncryption("secret"))
    pdf.drawString(72, 700, "1. TERM")
    pdf.save()
    with pytest.raises(ContractReadError, match="password"):
        read_contract(path)


@pytest.mark.parametrize("content, message", [
    (b"hello", "not a PDF or a Word"),
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest", "old Word"),
    (b"PK\x03\x04broken", "damaged"),
    (b"%PDF-1.4 broken", "damaged|no text"),
])
def test_other_bad_files(tmp_path, content, message):
    path = tmp_path / "contract.docx"
    path.write_bytes(content)
    with pytest.raises(ContractReadError, match=message):
        read_contract(path)


def test_missing_file():
    with pytest.raises(ContractReadError, match="not found"):
        read_contract("nowhere.pdf")


# ---- Word details ----------------------------------------------------------

def test_tracked_changes_and_line_breaks(tmp_path):
    d = docx.Document()
    d.add_paragraph("SALE AGREEMENT")
    p = d.add_paragraph("1. Price. The price is ")
    for tag, text_tag, text in (("w:ins", "w:t", "Rs. 500"), ("w:del", "w:delText", "Rs. 900")):
        change, run, t = OxmlElement(tag), OxmlElement("w:r"), OxmlElement(text_tag)
        t.text = text
        run.append(t)
        change.append(run)
        p._p.append(change)
    d.add_paragraph("2. DELIVERY\nThe goods shall be delivered in May.")
    path = tmp_path / "t.docx"
    d.save(path)
    c = read_contract(path)
    assert c.clauses[0].text == "The price is Rs. 500"
    assert rows(c)[1] == ("2", "DELIVERY", "The goods shall be")
    assert "tracked changes" in c.warnings[0]


def test_contract_laid_out_as_a_table(tmp_path):
    d = docx.Document()
    d.add_paragraph("SUPPLY AGREEMENT")
    t = d.add_table(rows=0, cols=2)
    for number, text in (("1.", "Price"), ("1.1", "The price is fixed."), ("2.", "Term"), ("2.1", "One year.")):
        cells = t.add_row().cells
        cells[0].text, cells[1].text = number, text
    path = tmp_path / "t.docx"
    d.save(path)
    assert rows(read_contract(path)) == [("1", "Price", ""), ("1.1", "", "The price is fixed."),
                                         ("2", "Term", ""), ("2.1", "", "One year.")]


def test_word_list_restart(tmp_path):
    """Two lists with one definition: the second restarts only if Word says so."""
    import samples.make_samples as s
    d = docx.Document()
    s._numbering(d, [("decimal", "%1."), ("lowerLetter", "(%2)")])
    root = d.part.numbering_part.element
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), "901")
    ref = OxmlElement("w:abstractNumId")
    ref.set(qn("w:val"), "900")
    override = OxmlElement("w:lvlOverride")
    override.set(qn("w:ilvl"), "1")
    start = OxmlElement("w:startOverride")
    start.set(qn("w:val"), "1")
    override.append(start)
    num.extend([ref, override])
    root.append(num)
    for level, num_id, text in ((0, 900, "First"), (1, 900, "one;"), (1, 900, "two."),
                                (0, 900, "Second"), (1, 901, "one;"), (1, 901, "two.")):
        p = d.add_paragraph(text)
        pr = p._p.get_or_add_pPr().get_or_add_numPr()
        pr.get_or_add_ilvl().val, pr.get_or_add_numId().val = level, num_id
    path = tmp_path / "t.docx"
    d.save(path)
    assert numbers(read_contract(path)) == ["1", "1(a)", "1(b)", "2", "2(a)", "2(b)"]


# ---- numbering styles ------------------------------------------------------

def test_article_and_section_keywords():
    c = split("JOINT VENTURE AGREEMENT", "ARTICLE I - DEFINITIONS", "1.1 In this Agreement:", "ARTICLE II", "CAPITAL",
              "2.1 The capital is Rs. 10 lakh.", "Section 27 of the Indian Contract Act, 1872 applies.")
    assert rows(c)[0][:2] == ("ARTICLE I", "DEFINITIONS")
    assert rows(c)[2][:2] == ("ARTICLE II", "CAPITAL")
    assert numbers(c) == ["ARTICLE I", "1.1", "ARTICLE II", "2.1"]
    assert c.clauses[-1].text.endswith("1872 applies.")


def test_roman_or_letter_i():
    letters = split("T", "1. Goods", *[f"({x}) item;" for x in "abcdefghij"])
    assert numbers(letters)[-2:] == ["1(i)", "1(j)"]
    roman = split("T", "1. Goods", *[f"({x}) item;" for x in "abcdefgh"], "(i) small;", "(ii) large;")
    assert numbers(roman)[-2:] == ["1(h)(i)", "1(h)(ii)"]


def test_other_styles():
    assert numbers(split("T", "1.0 SCOPE", "1.1 Work.", "2.0 PRICE", "2.1 Fixed.")) == ["1.0", "1.1", "2.0", "2.1"]
    assert numbers(split("T", "1) Scope of Work", "2) Price")) == ["1)", "2)"]
    assert numbers(split("T", "1. (a) The seller sells.", "(b) The buyer buys.", "2. Price")) == [
        "1", "1(a)", "1(b)", "2"]
    assert numbers(split("T", "I. SCOPE", "II. PRICE", "III. TERM")) == ["I", "II", "III"]
    assert numbers(split("T", "1. THAT the Licensor owns the flat.", "2. THAT the fee is Rs. 100.")) == ["1", "2"]


def test_numbers_inside_wrapped_sentences_are_not_clauses():
    c = split("LEASE", "1. TERM", "1.1 This Agreement is subject to clause", "1.2 below and to payment of", "2. The balance",
              "within", "30 days from", "15 March 2026 and the rate of", "1.2 percent under section", "2 Of the Act.",
              "1.2 It may be renewed.", new_paragraph=False)
    assert numbers(c) == ["1", "1.1", "1.2"]


def test_missing_number_is_flagged():
    c = split("T", "1. TERM", "2. PRICE", "4. NOTICES", "5. WAIVER")
    assert numbers(c) == ["1", "2", "4", "5"]
    assert c.warnings == ["Number jumps from 2 to 4. Check whether a clause is missing."]


def test_contents_list_is_removed():
    c = split("T", "TABLE OF CONTENTS", "1. TERM ........ 2", "2. PRICE 3", "1. TERM", "One year.", "2. PRICE", "Rs. 5.")
    assert numbers(c) == ["1", "2"]
    assert len(c.removed) == 3


def test_heading_above_the_number():
    c = split("T", "TERM", "1. This agreement lasts one year.", "PRICE", "2. The price is Rs. 5.")
    assert rows(c) == [("1", "TERM", "This agreement lasts one"), ("2", "PRICE", "The price is Rs.")]
    assert c.clauses[0].guesses


def test_unnumbered_whereas():
    c = split("T", "WHEREAS the Seller owns land.", "AND WHEREAS the Buyer wants it.",
              "NOW THIS DEED WITNESSETH AS UNDER:", "1. The Seller sells.", "2. The Buyer pays.")
    assert [x.text for x in c.clauses if x.part == "recitals"] == [
        "WHEREAS the Seller owns land.", "AND WHEREAS the Buyer wants it."]
    assert numbers(c) == ["1", "2"]


def test_companies_listed_as_parties():
    parties = ["1. Example Widgets Private Limited", "AND", "2. Placeholder Software LLP"]
    c = split("T", "BETWEEN", *parties, "WHEREAS:", "A. X sells.", "NOW THEREFORE it is agreed:", "1. TERM", "2. PRICE")
    assert rows(c, "parties")[0][2] == "Example Widgets Private Limited"
    assert numbers(c) == ["1", "2"]
    c = split("T", "BETWEEN", "(1) Mr. A; and", "(2) Ms. B", "1. SALE", "The seller sells.", "2. PRICE")
    assert numbers(c, "parties") == ["(1)", "(2)"]
    assert numbers(c) == ["1", "2"]


def test_bold_printed_twice(tmp_path):
    path = tmp_path / "bold.pdf"
    pdf = canvas.Canvas(str(path))
    for x in (72, 72.3):
        pdf.drawString(x, 700, "1. TERMINATION")
    pdf.drawString(72, 680, "Either party may end it.")
    pdf.save()
    assert rows(read_contract(path)) == [("1", "TERMINATION", "Either party may end")]


def test_recitals_without_a_now_line():
    c = split("T", "BACKGROUND", "A. The Client sells widgets.", "B. It needs software.", "1. SERVICES", "1.1 Work.")
    assert numbers(c, "recitals") == ["A", "B"]
    assert numbers(c) == ["1", "1.1"]


def test_now_it_is_agreed_inside_the_last_recital():
    opening = ("T", "WHEREAS:", "1. The Agency wants money.",
               "2. The Lender has approved it. Now it is hereby agreed by the parties as follows:")
    c = split(*opening, "i. The Lender may lend.", "ii. The Agency shall repay.", "3. Interest is yearly.", "4. Delhi courts.")
    assert numbers(c, "recitals") == ["1", "2"]
    assert numbers(c) == ["2(i)", "2(ii)", "3", "4"]
    assert c.clauses[1].text == "The Lender has approved it."
    assert "No clause numbers" not in " ".join(c.warnings)
    c = split(*opening, "1. The Lender may lend.", "2. The Agency shall repay.")
    assert numbers(c, "recitals") == ["1", "2"] and numbers(c) == ["1", "2"]


def test_contract_without_numbers():
    c = split("AGREEMENT", "Made between A and B.", "TERM", "One year.", "PRICE", "Rs. 5.", "IN WITNESS WHEREOF signed.")
    assert rows(c) == [("", "TERM", "One year."), ("", "PRICE", "Rs. 5.")]
    assert c.preamble == "Made between A and B."
    assert "No clause numbers" in c.warnings[0]


def test_numbers_restart_in_each_schedule():
    c = split("T", "1. TERM", "2. PRICE", "SCHEDULE I", "1. Goods one.", "2. Goods two.", "SCHEDULE II - FEES", "1. Fee.")
    assert numbers(c) == ["1", "2"]
    assert numbers(c, "SCHEDULE I") == ["", "1", "2"]
    assert numbers(c, "SCHEDULE II - FEES") == ["", "1"]
