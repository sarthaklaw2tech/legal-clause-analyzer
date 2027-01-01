"""Rebuild the two sample contracts. Everyone and everything in them is made up.

    python samples/make_samples.py
"""
from pathlib import Path

import docx
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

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


if __name__ == "__main__":
    make_pdf(HERE / "sample_leave_and_licence.pdf")
    make_docx(HERE / "sample_services_agreement.docx")
