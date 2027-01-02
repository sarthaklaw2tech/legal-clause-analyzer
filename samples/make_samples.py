"""Rebuild the sample contracts. Everyone and everything in them is made up.

    python samples/make_samples.py
"""
import sys
from pathlib import Path

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

sys.path.insert(0, str(Path(__file__).parent))
from company_contracts import CONTRACTS  # noqa: E402

HERE = Path(__file__).parent


def make_pdf(path):
    """Leave and licence agreement. The numbers are typed, as in most Indian deeds."""
    body = ParagraphStyle("body", fontName="Times-Roman", fontSize=11, leading=15, spaceAfter=7)
    sub = ParagraphStyle("sub", parent=body, leftIndent=24)
    subsub = ParagraphStyle("subsub", parent=body, leftIndent=48)
    centre = ParagraphStyle("centre", parent=body, alignment=TA_CENTER, fontName="Times-Bold")
    story = [Paragraph("LEAVE AND LICENCE AGREEMENT", centre), Spacer(1, 8)]

    def add(style, *texts):
        story.extend(Paragraph(t, style) for t in texts)

    add(body, "This Leave and Licence Agreement is made at Pune on this 5th day of January 2026",
        "BETWEEN",
        "1. Mr. Aarav Sampleson, aged 52 years, residing at 10 Example Road, Pune, hereinafter called the "
        "“Licensor” of the ONE PART;",
        "AND",
        "2. Ms. Diya Testwala, aged 31 years, residing at 22 Specimen Lane, Nagpur, hereinafter called the "
        "“Licensee” of the OTHER PART.",
        "WHEREAS:",
        "A. The Licensor is the owner of the premises described in the Schedule.",
        "B. The Licensee has asked for the use of the premises for residence, and the Licensor has agreed.",
        "NOW THIS AGREEMENT WITNESSETH AND IT IS HEREBY AGREED AS FOLLOWS:")
    add(body, "<b>1. LICENCE PERIOD</b>")
    add(sub, "1.1 The Licensor grants the Licensee leave to use the premises for a period of 11 months from "
             "15 January 2026, unless it is ended earlier under clause 6.2 or clause 1.2 below.",
        "1.2 The period may be renewed once, by a fresh agreement in writing signed by both parties.")
    add(body, "<b>2. LICENCE FEE AND DEPOSIT</b>")
    add(sub, "2.1 The Licensee shall pay a monthly licence fee of Rs. 25,000 on or before the 5th day of each month.",
        "2.2 The Licensee has paid an interest-free deposit of Rs. 1,00,000. The Licensor may deduct from it only:")
    add(subsub, "(a) unpaid licence fee;", "(b) unpaid charges for:")
    add(ParagraphStyle("s3", parent=subsub, leftIndent=72), "(i) electricity; and", "(ii) piped gas; and")
    add(subsub, "(c) the cost of repairing damage, other than fair wear and tear.")
    add(body, "<b>3. USE OF THE PREMISES</b>",)
    add(body, "The Licensee shall use the premises only as a residence for the Licensee and immediate family. "
              "The Licensee shall not carry on any trade there, and shall follow the rules of the housing society, "
              "a copy of which has been given to the Licensee.",
        "4. Maintenance: The Licensor shall carry out structural repairs. The Licensee shall carry out day-to-day "
        "repairs that cost less than Rs. 2,000 each.",
        "5. Inspection.- The Licensor may inspect the premises at a reasonable hour after giving 24 hours’ notice.",
        "5A. Parking. The Licensee may use one covered parking space in the building.")
    add(body, "<b>6. TERMINATION</b>")
    add(sub, "6.1 Either party may end this agreement by giving the other one month’s notice in writing.",
        "6.2 The Licensor may end this agreement at once if the licence fee is unpaid for 2 months in a row, or if "
        "the Licensee is in breach of clause 3 and has not put it right within 15 days of a written notice that "
        "describes the breach.")
    add(body, "<b>7. GOVERNING LAW AND JURISDICTION</b>",
        "This agreement is governed by the laws of India. The courts at Pune alone shall have jurisdiction.",
        "IN WITNESS WHEREOF the parties have signed this agreement on the date written above.",
        "Licensor: ____________________", "Licensee: ____________________")
    add(centre, "THE SCHEDULE ABOVE REFERRED TO")
    add(body, "Flat No. 00, Second Floor, Imaginary Apartments, 99 Example Road, Pune, of about 650 square feet.")

    def furniture(canvas, doc):
        canvas.setFont("Times-Roman", 9)
        canvas.drawString(72, A4[1] - 40, "Sample Leave and Licence Agreement (made up)")
        canvas.drawCentredString(A4[0] / 2, 30, f"Page {doc.page}")

    SimpleDocTemplate(str(path), pagesize=A4, title="Sample leave and licence agreement", author="Sample",
                      invariant=1).build(story, onFirstPage=furniture, onLaterPages=furniture)


def make_docx(path):
    """Services agreement that uses Word's automatic numbering."""
    d = docx.Document()
    num_id = _numbering(d, [("decimal", "%1."), ("decimal", "%1.%2"), ("lowerLetter", "(%3)"),
                            ("lowerRoman", "(%4)")])

    def para(level, text="", bold=""):
        p = d.add_paragraph()
        if level is not None:
            ppr = p._p.get_or_add_pPr()
            num = OxmlElement("w:numPr")
            for tag, value in (("w:ilvl", level), ("w:numId", num_id)):
                e = OxmlElement(tag)
                e.set(qn("w:val"), str(value))
                num.append(e)
            ppr.append(num)
        if bold:
            p.add_run(bold).bold = True
        p.add_run(text)
        return p

    d.add_heading("SERVICES AGREEMENT", 0)
    para(None, "This Services Agreement is made on 1 February 2026 between Example Widgets Private Limited "
               "(“Client”) and Placeholder Software LLP (“Service Provider”).")
    para(None, bold="RECITALS")
    para(None, "(A) The Client sells widgets in India.")
    para(None, "(B) The Service Provider builds software and has agreed to build an ordering system for the Client.")
    para(None, "NOW, THEREFORE, the parties agree as follows:")
    para(0, bold="Definitions")
    para(1, "“Deliverables” means the software and documents listed in Annexure A.")
    para(1, "“Fees” means the amounts set out in clause 3.")
    para(0, bold="Services")
    para(1, "The Service Provider shall deliver the Deliverables by the dates in Annexure A.")
    para(1, "The Service Provider shall:")
    para(2, "use suitably qualified staff;")
    para(2, "follow the Client’s written policies on:")
    para(3, "information security; and")
    para(3, "conduct at the workplace; and")
    para(2, "report progress every week.")
    para(0, bold="Fees and Taxes")
    para(1, "The Client shall pay each valid invoice within 45 days of receiving it.")
    para(1, "The Fees do not include GST. The Client may deduct income-tax at source as the law requires.")
    para(0, "Each party shall keep the other’s confidential information secret for 3 years after this "
            "Agreement ends.", bold="Confidentiality. ")
    para(0, "On full payment of the Fees, the Service Provider assigns to the Client all copyright in the "
            "Deliverables.", bold="Intellectual Property: ")
    para(0, bold="Dispute Resolution")
    para(1, "Disputes shall be referred to a sole arbitrator under the Arbitration and Conciliation Act, 1996.")
    para(1, "The seat of arbitration is Bengaluru.")
    para(None, "IN WITNESS WHEREOF the parties have signed this Agreement.")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "For the Client: ________", "For the Service Provider: ________"
    para(None, bold="ANNEXURE A")
    para(None, "1. Ordering website, by 30 April 2026.")
    para(None, "2. User manual, by 15 May 2026.")
    d.core_properties.author = "Sample"
    d.save(str(path))


def make_employment_docx(path):
    """Employment agreement with typed numbers, headings in Word's Heading style, bullets and a salary table."""
    d = docx.Document()
    p = d.add_paragraph()
    p.add_run("EMPLOYMENT AGREEMENT").bold = True
    d.add_paragraph("This Employment Agreement is made at Bengaluru on 2 March 2026 between Example Widgets Private "
                    "Limited, a company under the Companies Act, 2013 (the “Company”), and Ms. Kavya Mockerjee "
                    "(the “Employee”).")
    d.add_paragraph("The parties agree as follows:")
    for heading, *paras in [
        ("1. Appointment and Probation",
         "1.1 The Company appoints the Employee as Product Manager from 1 April 2026.",
         "1.2 The Employee is on probation for 6 months. The Company may extend it once by up to 3 months."),
        ("2. Place and Hours of Work", "The Employee shall work at the Company’s office in Bengaluru, for 48 hours "
         "a week at most."),
        ("3. Remuneration", "3.1 The Company shall pay the gross salary set out in Annexure 1, after deducting:",
         "* income-tax at source;", "* the Employee’s provident fund contribution; and", "* professional tax.",
         "3.2 Salary is paid on or before the 7th day of the next month."),
        ("4. Leave", "The Employee is entitled to 18 days of paid leave in a calendar year."),
        ("5. Confidentiality and Inventions",
         "5.1 The Employee shall not disclose the Company’s confidential information during or after employment.",
         "5.2 The Employee assigns to the Company all rights in work created in the course of employment."),
        ("6. Restrictive Covenants", "For 12 months after leaving, the Employee shall not:",
         "a) work for a competitor of the Company in India;", "b) solicit the Company’s clients; or",
         "c) solicit the Company’s employees."),
        ("7. Termination",
         "7.1 After probation, either party may end this Agreement by giving 60 days’ written notice or salary in "
         "lieu of notice.",
         "7.2 The Company may end this Agreement without notice for misconduct, which includes:",
         "(i) theft or fraud;", "(ii) absence without leave for more than 8 days in a row; and",
         "(iii) a breach of clause 5.",
         "7.3 On leaving, the Employee shall return all property of the Company."),
        ("8. Governing Law", "This Agreement is governed by the laws of India, and the courts at Bengaluru have "
         "jurisdiction."),
    ]:
        d.add_heading(heading, 2)
        for text in paras:
            if text.startswith("* "):
                d.add_paragraph(text[2:], style="List Bullet")
            else:
                d.add_paragraph(text)
    d.add_paragraph("IN WITNESS WHEREOF the parties have signed this Agreement.")
    d.add_paragraph("For the Company: ____________\tEmployee: ____________")
    p = d.add_paragraph()
    p.add_run("ANNEXURE 1 – SALARY").bold = True
    t = d.add_table(rows=0, cols=2)
    for row in (("Part", "Rs. per month"), ("Basic salary", "40,000"), ("House rent allowance", "16,000"),
                ("Special allowance", "24,000")):
        for cell, text in zip(t.add_row().cells, row):
            cell.text = text
    d.core_properties.author = "Sample"
    d.save(str(path))


def _styles():
    body = ParagraphStyle("body", fontName="Times-Roman", fontSize=12, leading=18, spaceAfter=6, alignment=TA_JUSTIFY)
    return body, ParagraphStyle("centre", parent=body, alignment=TA_CENTER, fontName="Times-Bold")


def make_lease_pdf(path):
    """Lease deed in the older style: no clause headings, THAT clauses, and lists restarting under each covenant."""
    body, centre = _styles()
    story = [Paragraph("LEASE DEED", centre)]
    for text in [
        "THIS LEASE DEED is made at New Delhi on this 10th day of April 2026 BETWEEN Mr. Rohan Fakeerchand, son of "
        "Mr. Mohan Fakeerchand, resident of 5 Example Enclave, New Delhi (the “Lessor”) AND Placeholder Traders LLP, "
        "having its office at 7 Specimen Market, New Delhi (the “Lessee”).",
        "WHEREAS the Lessor is the absolute owner of Shop No. 00, Imaginary Arcade, New Delhi, more fully described in "
        "the Schedule;",
        "AND WHEREAS the Lessee has approached the Lessor to take the said shop on lease;",
        "NOW THIS DEED WITNESSETH AS UNDER:",
        "1. That the Lessor lets the said shop to the Lessee for a term of 3 years from 1 May 2026, and this deed shall "
        "be registered under section 17 of the Registration Act, 1908.",
        "2. That the monthly rent is Rs. 60,000/- (Rupees Sixty Thousand only) plus GST, payable in advance on or before the "
        "7th day of each month, and shall increase by 5% after every 12 months.",
        "3. That the Lessee has paid a security deposit of Rs. 1,80,000/- by cheque No. 000000, which carries no interest.",
        "4. THE LESSEE COVENANTS WITH THE LESSOR AS FOLLOWS:",
        "(i) To pay the rent on time;",
        "(ii) To pay electricity and water charges as per the meters;",
        "(iii) Not to sublet the said shop or any part of it without written consent; and",
        "(iv) To use the said shop only for lawful trade.",
        "5. THE LESSOR COVENANTS WITH THE LESSEE AS FOLLOWS:",
        "(i) That the Lessee shall have quiet enjoyment of the said shop; and",
        "(ii) To pay the property tax.",
        "6. PROVIDED ALWAYS and it is agreed that if the rent is unpaid for two months, the Lessor may end this lease by a "
        "notice of 15 days under section 106 of the Transfer of Property Act, 1882, and re-enter the said shop.",
        "7. That the stamp duty and registration charges shall be paid by the Lessee alone.",
        "8. That disputes shall be decided by the courts at New Delhi.",
    ]:
        story.append(Paragraph(text, body))
    story.append(Paragraph("SCHEDULE OF PROPERTY", centre))
    for text in ["Shop No. 00, Ground Floor, Imaginary Arcade, New Delhi, of about 300 square feet, bounded as follows:",
                 "North: Road", "South: Shop No. 01", "East: Passage", "West: Open land",
                 "IN WITNESS WHEREOF the parties have signed this deed in the presence of the following witnesses.",
                 "WITNESSES:", "1. ____________________", "2. ____________________", "LESSOR", "LESSEE"]:
        story.append(Paragraph(text, body))

    def number(canvas, doc):
        canvas.setFont("Times-Roman", 10)
        canvas.drawCentredString(A4[0] / 2, 30, str(doc.page))

    SimpleDocTemplate(str(path), pagesize=A4, title="Sample lease deed", author="Sample", invariant=1).build(
        story, onFirstPage=number, onLaterPages=number)


def make_loan_pdf(path):
    """Loan agreement in a bank's style: contents list, articles, unnumbered definitions, a long list, a table."""
    body, centre = _styles()
    left = ParagraphStyle("left", parent=body, alignment=0)
    story = [Paragraph("LOAN AGREEMENT", centre), Paragraph("TABLE OF CONTENTS", centre)]
    articles = ["DEFINITIONS AND INTERPRETATION", "THE LOAN", "INTEREST AND REPAYMENT", "EVENTS OF DEFAULT",
                "MISCELLANEOUS"]
    for n, title in enumerate(articles, 1):
        story.append(Paragraph(f"ARTICLE {n} {title} {'.' * 20} {1 if n < 3 else 2}", left))

    def article(n):
        story.append(Paragraph(f"ARTICLE {n}", centre))
        story.append(Paragraph(articles[n - 1], centre))

    def add(*texts):
        story.extend(Paragraph(t, body) for t in texts)

    add("This Loan Agreement is made at Mumbai on 20 May 2026 between Specimen Finance Limited, a non-banking financial "
        "company (the “Lender”), and Example Widgets Private Limited (the “Borrower”).")
    article(1)
    add("1.1 <b>Definitions.</b> In this Agreement:",
        "“Business Day” means a day on which banks are open in Mumbai.",
        "“Default Interest” means the rate in Section 3.3.",
        "“Loan” means the sum of Rs. 50,00,000 lent under Section 2.1.",
        "1.2 <b>Interpretation.</b> Headings do not affect the meaning of this Agreement.")
    article(2)
    add("2.1 <b>Amount.</b> The Lender shall lend the Borrower Rs. 50,00,000 in one instalment.",
        "2.2 <b>Purpose.</b> The Borrower shall use the Loan only as working capital.",
        "2.3 <b>Conditions.</b> The Lender need not lend until it has received:",
        "(a) a certified copy of the board resolution under section 179 of the Companies Act, 2013;",
        "(b) a demand promissory note; and", "(c) proof that stamp duty has been paid.")
    article(3)
    add("3.1 <b>Interest.</b> The Loan carries interest at 12.5% per annum, calculated on the daily balance and payable on the "
        "last Business Day of each month.",
        "3.2 <b>Repayment.</b> The Borrower shall repay the Loan as follows:")
    story.append(Table([["Instalment", "Due date", "Amount (Rs.)"], ["1", "30 November 2026", "25,00,000"],
                        ["2", "31 May 2027", "25,00,000"]]))
    add("3.3 <b>Default Interest.</b> An overdue amount carries further interest at 2% per annum from the due date until "
        "it is paid.")
    article(4)
    add("4.1 Each of these is an Event of Default:", "(a) the Borrower fails to pay on the due date;",
        "(b) a statement made by the Borrower is untrue in a material way;",
        "(c) the Borrower breaches this Agreement and does not put it right within 30 days;",
        "(d) a creditor takes possession of the Borrower’s assets;", "(e) the Borrower stops its business;",
        "(f) an application against the Borrower is admitted under the Insolvency and Bankruptcy Code, 2016;",
        "(g) the security becomes invalid;", "(h) control of the Borrower changes without consent;",
        "(i) a licence that the Borrower needs is cancelled; and", "(j) any event with a material adverse effect.",
        "4.2 On an Event of Default, the Lender may by notice demand the whole Loan at once.")
    article(5)
    add("5.1 <b>Notices.</b> A notice must be in writing and sent to the address above.",
        "5.2 <b>Governing law.</b> This Agreement is governed by the laws of India, and the courts at Mumbai have jurisdiction.",
        "IN WITNESS WHEREOF the parties have signed this Agreement.", "For the Lender: ____________",
        "For the Borrower: ____________")

    def furniture(canvas, doc):
        canvas.setFont("Times-Roman", 9)
        canvas.drawString(72, A4[1] - 40, "Loan Agreement (made-up sample)")
        canvas.drawRightString(A4[0] - 72, 30, f"Page {doc.page} of 2")

    SimpleDocTemplate(str(path), pagesize=A4, title="Sample loan agreement", author="Sample", invariant=1).build(
        story, onFirstPage=furniture, onLaterPages=furniture)


def _numbering(d, levels):
    root = d.part.numbering_part.element
    abstract = OxmlElement("w:abstractNum")
    abstract.set(qn("w:abstractNumId"), "900")
    for i, (fmt, text) in enumerate(levels):
        lvl = OxmlElement("w:lvl")
        lvl.set(qn("w:ilvl"), str(i))
        for tag, value in (("w:start", "1"), ("w:numFmt", fmt), ("w:lvlText", text)):
            e = OxmlElement(tag)
            e.set(qn("w:val"), value)
            lvl.append(e)
        abstract.append(lvl)
    root.insert(0, abstract)
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), "900")
    ref = OxmlElement("w:abstractNumId")
    ref.set(qn("w:val"), "900")
    num.append(ref)
    root.append(num)
    return 900


def make_company_docx(path, title, opening, clauses):
    """An NDA, a shareholders' agreement and a software agreement, with typed numbers."""
    d = docx.Document()
    d.add_paragraph().add_run(title).bold = True
    for text in opening:
        d.add_paragraph(text)
    d.add_paragraph("THE PARTIES AGREE AS FOLLOWS:")
    for n, (heading, texts) in enumerate(clauses, 1):
        d.add_paragraph().add_run(f"{n}. {heading}").bold = True
        for m, text in enumerate(texts, 1):
            d.add_paragraph(f"{n}.{m} {text}")
    d.add_paragraph("IN WITNESS WHEREOF the parties have signed this Agreement on the date written above.")
    d.add_paragraph("Signed by: ____________________     Signed by: ____________________")
    d.save(path)


if __name__ == "__main__":
    make_pdf(HERE / "sample_leave_and_licence.pdf")
    make_docx(HERE / "sample_services_agreement.docx")
    make_employment_docx(HERE / "sample_employment_agreement.docx")
    make_lease_pdf(HERE / "sample_lease_deed.pdf")
    make_loan_pdf(HERE / "sample_loan_agreement.pdf")
    for name, title, opening, clauses in CONTRACTS:
        make_company_docx(HERE / name, title, opening, clauses)
