"""Rebuild the sample reports from the made-up contracts.

    python samples/make_reports.py
"""
import datetime
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent))

from compliance_report import build_report, save_report  # noqa: E402
from compliance_report.facts import SAMPLES  # noqa: E402

AS_OF = datetime.date(2027, 1, 1)


def make_reports(folder):
    for name, facts in SAMPLES.items():
        report = build_report(HERE / name, facts, AS_OF)
        stem = Path(name).stem.replace("sample_", "")
        save_report(report, Path(folder) / f"{stem}_report.md")
        if stem == "employment_agreement":
            save_report(report, Path(folder) / f"{stem}_report.docx")


if __name__ == "__main__":
    make_reports(HERE / "reports")
