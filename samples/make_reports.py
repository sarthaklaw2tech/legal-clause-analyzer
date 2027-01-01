"""Rebuild the sample reports from the made-up contracts.

    python samples/make_reports.py
"""
import datetime
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

from compliance_report import build_report, save_report  # noqa: E402

AS_OF = datetime.date(2027, 1, 1)
NO = {"foreign_party": False, "consumer": False}
SAMPLES = {
    "sample_employment_agreement.docx": {"agreement_type": "employment", "state": "Karnataka", "worker": False, **NO},
    "sample_services_agreement.docx": {"agreement_type": "services", "state": "Karnataka", "supplier_size": "small",
                                       "public_sector_buyer": False, **NO},
    "sample_lease_deed.pdf": {"agreement_type": "lease", "state": "Delhi", **NO},
    "sample_loan_agreement.pdf": {"agreement_type": "loan", "state": "Maharashtra", "rbi_regulated_lender": True,
                                  "individual_borrower": False, **NO},
}


def make_reports(folder):
    for name, facts in SAMPLES.items():
        report = build_report(HERE / name, facts, AS_OF)
        stem = Path(name).stem.replace("sample_", "")
        save_report(report, Path(folder) / f"{stem}_report.md")
        if stem == "employment_agreement":
            save_report(report, Path(folder) / f"{stem}_report.docx")


if __name__ == "__main__":
    make_reports(HERE / "reports")
