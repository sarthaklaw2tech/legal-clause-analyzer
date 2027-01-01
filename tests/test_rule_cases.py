"""One or more invented clauses for every rule that reads clause wording."""
import datetime

import pytest

from rulebook import check_clause, load_rules

BAD, CHECK, FINE = "non_compliant", "needs_review", "no_issue_found"
AFTER_DPDP = datetime.date(2027, 6, 1)
BEFORE_DPDP = datetime.date(2027, 1, 1)

SMALL = {"supplier_size": "small"}
BUYER = {"consumer": True}
FOREIGN, INDIAN = {"foreign_party": True}, {"foreign_party": False}
STAFF = {"agreement_type": "employment", "worker": True}
LEASE_MH = {"agreement_type": "lease", "state": "Maharashtra"}
BANK_LOAN = {"agreement_type": "loan", "rbi_regulated_lender": True, "individual_borrower": True}
PRIVATE_LOAN = {"agreement_type": "loan", "rbi_regulated_lender": False, "state": "Maharashtra"}

CASES = [
    ("VAL-01", CHECK, None, "The second party is a minor acting through no guardian."),
    ("VAL-02", BAD, None, "The Agent shall pay a bribe to clear the goods."),
    ("VAL-02", None, None, "Neither party shall pay any bribe, and both shall comply with the law."),
    ("VAL-03", BAD, None, "After leaving service the Manager shall not work for a rival."),
    ("VAL-04", FINE, None, "While employed, the Manager shall not assist any competitor."),
    ("VAL-05", CHECK, None, "As the goodwill is sold, the Seller agrees not to run a similar business."),
    ("VAL-06", BAD, None, "All claims are extinguished if not filed within 90 days of the event."),
    ("VAL-07", BAD, None, "The Dealer waives the right to approach any court."),
    ("VAL-07", None, None, "No party shall file a suit before trying mediation."),
    ("VAL-08", CHECK, None, "The price for the second year is to be mutually agreed."),
    ("VAL-09", CHECK, None, "On breach the Vendor shall pay a penalty of Rs. 5,00,000."),
    ("VAL-10", CHECK, None, "The Owner promises the land without any consideration."),
    ("STA-01", BAD, None, "This deed shall be stamped within a month after signing."),
    ("STA-01", FINE, None, "The agreement shall be duly stamped on or before its execution."),
    ("REG-01", BAD, None, "This lease for a term of 5 years shall not be registered."),
    ("REG-01", FINE, None, "The lease deed shall be registered with the Sub-Registrar."),
    ("REG-02", BAD, None, "The sale of the plot is complete although the deed is unregistered."),
    ("REG-03", BAD, None, "The deed shall be registered within 8 months of signing."),
    ("COM-03", FINE, None, "This deal is in the ordinary course of business and at arm's length."),
    ("MSM-01", BAD, SMALL, "Bills are paid within 75 days."),
    ("MSM-03", BAD, SMALL, "No interest shall be payable on delayed payments."),
    ("MSM-03", BAD, SMALL, "Overdue sums carry interest at 1% per month."),
    ("MSM-03", None, SMALL, "Overdue sums carry interest at 2% per month."),
    ("MSM-03", FINE, SMALL, "Late sums carry interest at three times the bank rate."),
    ("MSM-04", CHECK, SMALL, "Payment disputes go only to the courts at Pune."),
    ("MSM-06", CHECK, SMALL, "Bills are paid within 75 days."),
    ("TDS-01", CHECK, INDIAN, "Tax is deducted under section 194J."),
    ("TDS-02", CHECK, INDIAN, "Tax is deducted under section 194C."),
    ("TDS-03", CHECK, INDIAN, "Tax is deducted under section 194-I."),
    ("TDS-05", CHECK, FOREIGN, "All fees are net of taxes and shall be grossed up."),
    ("TDS-06", BAD, None, "The Client shall pay the full fee without any deduction."),
    ("TDS-06", None, None, "The fee is paid without deduction, except tax required by law."),
    ("TDS-06", FINE, None, "The Client shall deduct tax at source from each payment."),
    ("GST-02", CHECK, None, "The balance is payable within 200 days of the invoice."),
    ("GST-04", CHECK, None, "The Supplier shall raise an invoice within 60 days of the service."),
    ("GST-06", CHECK, None, "For reverse charge supplies the Supplier shall charge GST."),
    ("FEM-01", CHECK, FOREIGN, "The overseas buyer shall pay within 15 months of export."),
    ("FEM-01", FINE, FOREIGN, "The overseas buyer shall pay within 3 months of export."),
    ("FEM-02", BAD, FOREIGN, "The fee shall be paid in cash to the local agent."),
    ("FEM-03", CHECK, FOREIGN, "Sums owed by each side are set off automatically."),
    ("DPD-02", FINE, None, "The Vendor shall protect personal data with security safeguards."),
    ("DPD-03", CHECK, None, "The Vendor shall report a data breach within 5 days."),
    ("DPD-03", None, None, "The Vendor shall report a data breach within 24 hours."),
    ("DPD-04", CHECK, None, "The Vendor may keep personal data forever."),
    ("DPD-05", BAD, None, "By signing, the customer consents to use of their data for any purpose."),
    ("DPD-06", CHECK, None, "The Vendor is solely liable for all personal data."),
    ("DPD-08", BAD, None, "The app may track children to improve its service."),
    ("ITA-01", CHECK, None, "The Company is not liable if customer data is stolen."),
    ("ITA-02", BAD, None, "The Agency may sell personal information without the person's consent."),
    ("ITA-03", FINE, None, "The parties may sign this agreement electronically."),
    ("ITA-04", BAD, None, "The power of attorney shall be signed digitally."),
    ("CPY-01", BAD, None, "The Author assigns the copyright orally."),
    ("CPY-04", CHECK, None, "All artwork is a work made for hire."),
    ("CPY-05", CHECK, None, "The Studio owns rights in all media now known or hereafter invented."),
    ("PAT-01", BAD, None, "The patent is licensed by a side letter."),
    ("PAT-02", BAD, None, "The patent licensee shall not challenge the validity of the patent."),
    ("TMK-01", CHECK, None, "The trade mark is assigned without goodwill."),
    ("TMK-03", FINE, None, "The trademark licence requires the Owner's quality standards."),
    ("CMP-01", BAD, None, "The competitors shall divide the market by city."),
    ("CMP-01", CHECK, None, "The parties shall divide the customers between them."),
    ("CMP-02", CHECK, None, "The Dealer shall not resell the goods below the listed price."),
    ("CMP-04", CHECK, None, "The software licensee shall not use other products."),
    ("CON-01", CHECK, BUYER, "A security deposit of Rs. 2,00,000 is required."),
    ("CON-02", CHECK, BUYER, "A late customer shall pay a penalty of Rs. 50,000."),
    ("CON-03", BAD, BUYER, "The borrower may not prepay the loan."),
    ("CON-04", BAD, BUYER, "The Operator may terminate the plan without giving any reason."),
    ("CON-05", CHECK, BUYER, "The Company may assign this contract without the customer's consent."),
    ("CON-06", CHECK, BUYER, "The Company may revise the charges without notice."),
    ("CON-07", BAD, BUYER, "No refund is given, even for defective goods."),
    ("CON-07", FINE, BUYER, "Defective goods will be replaced within a week."),
    ("IBC-01", CHECK, None, "Either side may terminate if the other becomes insolvent."),
    ("IBC-03", BAD, None, "The Supplier may stop the electricity if the customer enters insolvency."),
    ("IBC-05", CHECK, None, "The Supplier has a statutory lien on the goods."),
    ("ARB-01", CHECK, None, "Any dispute can be submitted to arbitration."),
    ("ARB-01", None, None, "Any dispute that may arise shall be referred to arbitration."),
    ("ARB-02", BAD, None, "The sole arbitrator shall be appointed by the Lender."),
    ("ARB-02", FINE, None, "The parties shall jointly appoint the arbitrator."),
    ("ARB-03", CHECK, None, "The arbitration panel is maintained by the Railways."),
    ("ARB-04", BAD, None, "The tribunal shall have two arbitrators."),
    ("ARB-04", None, None, "The tribunal shall have three arbitrators."),
    ("ARB-06", CHECK, INDIAN, "This contract is governed by the laws of England."),
    ("ARB-07", CHECK, None, "Each party bears its own costs of the arbitration."),
    ("ARB-08", CHECK, None, "The arbitrator shall award no interest."),
    ("ARB-09", CHECK, None, "A claim is waived unless arbitration starts within 60 days."),
    ("CCA-01", CHECK, None, "Either party may sue without first attempting mediation."),
    ("CCA-01", FINE, None, "The parties shall attempt mediation before filing any suit."),
    ("LIM-01", BAD, None, "No suit shall be brought after six months from the breach."),
    ("LIM-02", BAD, None, "The Buyer waives the plea of limitation."),
    ("LIM-03", CHECK, None, "The debt is deemed acknowledged every year."),
    ("LIM-03", FINE, None, "The Borrower shall acknowledge the debt in a signed letter."),
    ("EMP-03", BAD, STAFF, "Salary is paid by the 15th of the following month."),
    ("EMP-03", FINE, STAFF, "Salary is paid by the 5th of the following month."),
    ("EMP-04", BAD, STAFF, "Final dues are paid within 45 days of the last working day."),
    ("EMP-05", BAD, STAFF, "The Company may deduct any amount from the salary."),
    ("EMP-06", BAD, STAFF, "Overtime is included in the salary."),
    ("EMP-06", FINE, STAFF, "Overtime is paid at twice the normal rate."),
    ("EMP-07", BAD, STAFF, "The employee gives up all unpaid wages on leaving."),
    ("EMP-08", CHECK, STAFF, "Fixed-term staff are not entitled to gratuity."),
    ("EMP-09", CHECK, STAFF, "Staff may be retrenched with 7 days notice."),
    ("EMP-10", CHECK, STAFF, "The Company may change shifts without notice."),
    ("EMP-11", BAD, STAFF, "Unused leave is forfeited on resignation."),
    ("EMP-12", CHECK, STAFF, "No gratuity is payable."),
    ("EMP-13", CHECK, STAFF, "If the trainee leaves before two years, he shall pay Rs. 1,00,000."),
    ("LSE-01", CHECK, LEASE_MH, "The licensee shall get this agreement registered."),
    ("LSE-02", CHECK, LEASE_MH, "Notice may be given orally."),
    ("LOA-01", BAD, BANK_LOAN, "On default, penal interest of 2% applies."),
    ("LOA-01", None, BANK_LOAN, "“Overdue Interest” shall mean the default interest described in Schedule 4."),
    ("LOA-01", BAD, BANK_LOAN, "“Overdue Interest” shall mean default interest of 3% a month."),
    ("LOA-02", BAD, BANK_LOAN, "Penal charges are added to the principal."),
    ("LOA-03", CHECK, BANK_LOAN, "The Bank may levy penal charges."),
    ("LOA-04", BAD, BANK_LOAN, "A floating rate loan attracts a prepayment charge of 2%."),
    ("LOA-05", CHECK, BANK_LOAN, "On recall of the loan a prepayment fee applies."),
    ("LOA-07", CHECK, PRIVATE_LOAN, "Interest is compounded monthly."),
    ("LOA-08", CHECK, BANK_LOAN, "A memorandum records the deposit of title deeds."),
    ("VAL-X1", FINE, None, "Acts of God excuse delay."),
]


@pytest.mark.parametrize("rule, verdict, facts, clause", CASES)
def test_rule(rule, verdict, facts, clause):
    as_of = BEFORE_DPDP if rule == "ITA-01" else AFTER_DPDP
    found = {f["rule_id"]: f["verdict"]
             for f in check_clause(clause, facts, as_of=as_of)["findings"]}
    assert found.get(rule) == verdict


def test_every_clause_rule_has_a_case():
    with_clause_check = {r["id"] for r in load_rules()
                         if any(c["type"] == "clause" for c in r["checks"])}
    assert with_clause_check == {rule for rule, *_ in CASES}
