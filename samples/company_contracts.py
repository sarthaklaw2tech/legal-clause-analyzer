"""The text of three made-up company contracts. make_samples.py turns them into Word files.

Everyone and everything in them is invented. Some terms are wrong on purpose, so that the
checker has something to find, and PROBLEMS says which. No lawyer has reviewed that list.
"""

NDA = ("sample_nda.docx", "MUTUAL NON-DISCLOSURE AGREEMENT", [
    "This Agreement is made at Bengaluru on 4 January 2027 between Samplewave Technologies Private Limited, a company "
    "incorporated under the Companies Act, 2013 with its registered office at 1 Example Street, Bengaluru (“Samplewave”), and "
    "Testora Analytics Private Limited, a company incorporated under the Companies Act, 2013 with its registered office at "
    "2 Specimen Road, Bengaluru (“Testora”). Each is a “Party”.",
    "The Parties wish to share information in order to decide whether to work together on a software product (the “Purpose”)."],
    [("Confidential Information", [
        "“Confidential Information” means all business, technical and financial information that one Party discloses to the other "
        "for the Purpose, in any form, and that is marked confidential or that a reasonable person would understand to be confidential.",
        "It does not include information that is public without a breach of this Agreement, that the receiving Party already knew, or "
        "that it developed independently."]),
     ("Duty of Confidence", [
        "The receiving Party shall use Confidential Information only for the Purpose and shall protect it with at least reasonable care.",
        "The receiving Party may disclose Confidential Information to employees and advisers who need to know it and are bound by similar duties."]),
     ("Disclosure Required by Law", [
        "The receiving Party shall not disclose Confidential Information to any court, regulator or police authority in any "
        "circumstances, even if the law or a court order requires the disclosure."]),
     ("Personal Data", [
        "Testora may use the names, phone numbers and purchase history of Samplewave’s customers that it receives under this "
        "Agreement for its own marketing. No notice to those customers and no consent from them is needed."]),
     ("No Licence", [
        "Nothing in this Agreement transfers or licenses any patent, copyright, trade mark or other intellectual property right."]),
     ("Restriction on Business", [
        "For three years after this Agreement ends, neither Party shall develop, sell or invest in any analytics software anywhere in India."]),
     ("Non-Solicitation", [
        "During this Agreement and for six months afterwards, neither Party shall actively solicit an employee of the other whom it met "
        "through the Purpose. General job advertisements are not solicitation."]),
     ("Term and Return", [
        "This Agreement runs for two years. The duties of confidence continue for three years after it ends.",
        "On request, the receiving Party shall return or destroy Confidential Information within 30 days."]),
     ("Damages for Breach", [
        "A Party that breaches this Agreement in any respect, however small, shall pay the other Rs. 5,00,00,000 as a penalty, whether "
        "or not any loss is suffered."]),
     ("Time Limit for Claims", [
        "No claim under this Agreement may be brought after 90 days from the event that gave rise to it, and every right is "
        "extinguished at the end of that period."]),
     ("Electronic Signature", [
        "This Agreement may be signed electronically in any manner that the Information Technology Act, 2000 recognises, and in counterparts."]),
     ("Governing Law and Courts", [
        "This Agreement is governed by the laws of India. The courts at Bengaluru have exclusive jurisdiction."])])

SHAREHOLDERS = ("sample_shareholders_agreement.docx", "SHAREHOLDERS’ AGREEMENT", [
    "This Agreement is made at Mumbai on 4 January 2027 between Mockfin Foods Private Limited, a company incorporated under the "
    "Companies Act, 2013 (the “Company”), Mr. Rohan Exampleson, aged 41 years, residing at 3 Example Lane, Mumbai (the “Founder”), and "
    "Placeholder Ventures LLP, a limited liability partnership registered in India (the “Investor”).",
    "The Investor has agreed to buy 20 per cent of the equity shares of the Company on the terms below."],
    [("Subscription", [
        "The Investor shall pay Rs. 4,00,00,000 for 20,000 equity shares of Rs. 10 each.",
        "The Company shall allot the shares within 200 days after it receives the money. Until then it may use the money for its daily expenses."]),
     ("Board of Directors", [
        "The Board shall have four directors. The Investor may nominate one and the Founder may nominate the others.",
        "As the Company is small, its Board need meet only once in two years."]),
     ("Quorum", [
        "The quorum for a Board meeting is two directors or one third of the total strength, whichever is higher, and shall include the "
        "Investor’s nominee unless the nominee waives it in writing."]),
     ("Matters Needing Investor Consent", [
        "The Company shall not change its Articles, issue new shares or sell its main business without the Investor’s prior written consent. "
        "Any approval that the Companies Act, 2013 requires from the Board or the members is also needed."]),
     ("Contracts with the Founder’s Family", [
        "The Company may buy goods from, and lease property from, any firm owned by the Founder or the Founder’s relatives at any price. "
        "Such contracts need not be disclosed to or approved by the Board or the members."]),
     ("Loans to the Founder", [
        "The Company shall lend the Founder, who is a director, up to Rs. 1,00,00,000 without interest whenever the Founder asks."]),
     ("Transfer of Shares", [
        "A shareholder who wishes to sell shares shall first offer them to the other shareholders at the same price. They have 30 days to accept.",
        "The Company shall amend its Articles so that they contain this clause."]),
     ("Assured Buy-back", [
        "If there is no public issue within five years, the Company shall itself buy back all the Investor’s shares at a return of 25 per cent "
        "a year, even if it has no free reserves and whatever the limits in any law."]),
     ("Directors’ Protection", [
        "The Company shall indemnify every director against all liability, including liability for the director’s own fraud, breach of duty "
        "and wilful default, and no director may ever be sued for these."]),
     ("Information Rights", [
        "The Company shall give the Investor its audited accounts within 180 days after each financial year and may refuse access to "
        "unpublished information that the law requires it to keep confidential."]),
     ("Founder’s Commitment", [
        "While the Founder is employed by the Company, the Founder shall work only for the Company."]),
     ("Minority Rights", [
        "The Investor gives up for ever its right to apply to the National Company Law Tribunal about oppression or mismanagement."]),
     ("Disputes", [
        "Any dispute shall be referred to arbitration by a sole arbitrator appointed by the Founder alone. The seat is Mumbai and the "
        "Arbitration and Conciliation Act, 1996 applies."]),
     ("Governing Law", ["This Agreement is governed by the laws of India."])])

SOFTWARE = ("sample_software_agreement.docx", "SOFTWARE SERVICES AND TECHNOLOGY LICENCE AGREEMENT", [
    "This Agreement is made at Hyderabad on 4 January 2027 between Dummysoft Solutions Private Limited, a company incorporated under the "
    "Companies Act, 2013 and a registered small enterprise (the “Provider”), and Fictional Retail Limited, a company incorporated under "
    "the Companies Act, 2013 (the “Customer”).",
    "The Customer wishes to use the Provider’s online inventory software and to have additional modules written for it."],
    [("Licence", [
        "The Provider grants the Customer a non-exclusive, non-transferable right to use the software in India for its own business during the term."]),
     ("Ownership of New Modules", [
        "The Customer shall own everything that the Provider writes for it. This is agreed orally and the Parties will not sign any assignment of copyright."]),
     ("Improvements", [
        "If the Customer improves the software or invents anything while using it, the improvement belongs to the Provider without payment, and "
        "the Customer shall never challenge the validity of any patent of the Provider."]),
     ("Fees and Payment", [
        "The Customer shall pay Rs. 6,00,000 each quarter within 120 days after it accepts an invoice. No interest is payable on a late payment."]),
     ("Taxes", [
        "Fees are exclusive of GST, which the Customer shall pay against a valid tax invoice. The Customer may deduct income tax at source "
        "as the law requires and shall give the certificate."]),
     ("Use of Trade Marks", [
        "The Customer may show the Provider’s registered trade mark only in the form that the Provider approves, and the Provider may check "
        "the quality of the services sold under it."]),
     ("Personal Data", [
        "The Provider processes the personal data of the Customer’s shoppers only on the Customer’s written instructions, keeps reasonable "
        "security safeguards, tells the Customer without delay about a breach, and erases the data when the services end."]),
     ("Children", [
        "The Provider may track the shopping behaviour of users below eighteen and show them targeted advertisements, and need not ask their parents."]),
     ("Security Incidents", [
        "If there is a cyber attack, the Provider shall keep it secret and shall not report it to any government agency or to the persons whose data was taken."]),
     ("Prices", [
        "The Customer shall not resell its products to shoppers below the price that the Provider fixes, and shall not buy inventory software from anyone else for ten years."]),
     ("Warranty", [
        "The Provider shall correct a defect that the Customer reports within 90 days after delivery."]),
     ("Liability", [
        "Each Party’s total liability in a year is limited to the fees paid in that year. This limit does not apply to fraud, wilful default, "
        "death or personal injury, or breach of confidence."]),
     ("End on Insolvency", [
        "If insolvency proceedings start against the Customer, this Agreement ends at once and the Provider may switch off the software during any moratorium."]),
     ("Term and Termination", [
        "This Agreement runs for three years. Either Party may end it if the other does not cure a material breach within 30 days after written notice."]),
     ("Governing Law and Disputes", [
        "This Agreement is governed by the laws of India. Disputes go to arbitration at Hyderabad before one arbitrator whom both Parties "
        "choose, or whom the court appoints if they cannot agree."])])

CONTRACTS = (NDA, SHAREHOLDERS, SOFTWARE)

# Clause numbers that are wrong on purpose, with the law that the author had in mind.
PROBLEMS = {
    "sample_nda.docx": {3: "Contract Act s.23", 4: "DPDP Act ss.4 to 6", 6: "Contract Act s.27", 9: "Contract Act s.74",
                        10: "Contract Act s.28"},
    "sample_shareholders_agreement.docx": {1: "Companies Act s.42", 2: "Companies Act s.173", 5: "Companies Act ss.184, 188",
                                           6: "Companies Act s.185", 8: "Companies Act s.68", 9: "Contract Act s.23",
                                           12: "Companies Act ss.241, 242", 13: "Arbitration Act s.12(5)"},
    "sample_software_agreement.docx": {2: "Copyright Act s.19", 3: "Patents Act s.140", 4: "MSMED Act ss.15, 16",
                                       8: "DPDP Act s.9", 9: "IT Act s.70B and DPDP Act s.8(6)", 10: "Competition Act s.3(4)",
                                       13: "IBC s.14"},
}
