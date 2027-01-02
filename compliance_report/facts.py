"""The facts that the rules need and the contract cannot be trusted to show."""
from rulebook import check_whole_contract
from rulebook.engine import FACTS

# fact: (name in the report, question)
LABELS = {
    "agreement_type": ("Agreement type", "What kind of agreement is this? (For a flat, shop or office, "
                                         "choose lease, even if it is a leave and licence.)"),
    "state": ("State", "In which State is it signed, or where is the property?"),
    "supplier_size": ("Supplier's size (MSMED Act)", "How big is the supplier under the MSMED Act?"),
    "consumer": ("Consumer", "Is the buyer, tenant or borrower a consumer (personal use, not business)?"),
    "foreign_party": ("Foreign party", "Is any party outside India?"),
    "public_sector_buyer": ("Public sector buyer", "Is the buyer a Central public sector enterprise?"),
    "worker": ("Worker (Labour Codes)", 'Is the employee a "worker" under the Labour Codes '
                                        "(in general, not a manager or a higher-paid supervisor)?"),
    "rbi_regulated_lender": ("RBI-regulated lender", "Is the lender a bank, an NBFC or another RBI-regulated lender?"),
    "individual_borrower": ("Individual borrower", "Is the borrower an individual borrowing for non-business use?"),
}


_NAMES = {True: "Yes", False: "No", "nda": "confidentiality (NDA)", "shareholders": "shareholders or investment",
          "software": "software or technology"}


def show(value):
    return _NAMES.get(value, str(value))


def parse(fact, text):
    """Turn typed text into a value the rules accept. Raises ValueError if it is not one."""
    allowed = FACTS[fact]
    text = " ".join(text.split()).lower()
    if allowed == [True, False]:
        if text in ("yes", "y"):
            return True
        if text in ("no", "n"):
            return False
        raise ValueError("answer yes or no")
    for value in allowed:
        if text in (value.lower(), show(value).lower()):
            return value
    raise ValueError("choose one of: " + ", ".join(allowed))


def needed(facts, as_of=None):
    """The facts that matter for this contract, in order, whether or not they are answered yet."""
    return [fact for fact in LABELS
            if fact in check_whole_contract([], {k: v for k, v in facts.items() if k != fact}, as_of)["facts_needed"]]


def ask(texts, facts, as_of=None, read=input, write=print):
    """Ask only for the facts that would let more rules run on this contract."""
    facts = dict(facts)
    asked_any = False
    for fact, (_, question) in LABELS.items():
        if fact in facts or fact not in check_whole_contract(texts, facts, as_of)["facts_needed"]:
            continue
        if not asked_any:
            write("The rules need a few facts. Press Enter if you do not know one.\n")
            asked_any = True
        yes_no = FACTS[fact] == [True, False]
        options = ["yes", "no"] if yes_no else FACTS[fact]
        write(question)
        if not yes_no:
            write("\n".join(f"  {n}. {v}" for n, v in enumerate(options, 1)))
        while True:
            answer = read("  yes or no: " if yes_no else "  number or name: ").strip()
            if not answer:
                break
            if not yes_no and answer.isdigit() and 1 <= int(answer) <= len(options):
                answer = options[int(answer) - 1]
            try:
                facts[fact] = parse(fact, answer)
                break
            except ValueError as error:
                write(f"  Please {error}.")
    return facts


# The made-up contracts in samples/, each with the right answers.
_NO = {"foreign_party": False, "consumer": False}
SAMPLES = {
    "sample_employment_agreement.docx": {"agreement_type": "employment", "state": "Karnataka", "worker": False, **_NO},
    "sample_services_agreement.docx": {"agreement_type": "services", "state": "Karnataka", "supplier_size": "small",
                                       "public_sector_buyer": False, **_NO},
    "sample_lease_deed.pdf": {"agreement_type": "lease", "state": "Delhi", **_NO},
    "sample_loan_agreement.pdf": {"agreement_type": "loan", "state": "Maharashtra", "rbi_regulated_lender": True,
                                  "individual_borrower": False, **_NO},
    "sample_nda.docx": {"agreement_type": "nda", "state": "Karnataka", **_NO},
    "sample_shareholders_agreement.docx": {"agreement_type": "shareholders", "state": "Maharashtra", **_NO},
    "sample_software_agreement.docx": {"agreement_type": "software", "state": "Telangana", "supplier_size": "small",
                                       "public_sector_buyer": False, **_NO},
}
