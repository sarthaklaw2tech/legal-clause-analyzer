"""Turn a PDF or Word contract into a readable compliance report.

    from compliance_report import build_report, save_report
    report = build_report("samples/sample_services_agreement.docx",
                          {"agreement_type": "services", "state": "Karnataka"})
    save_report(report, "reports/services.docx")     # or .md
"""
from .build import build_report
from .layout import layout
from .writers import save_report

__all__ = ["build_report", "layout", "save_report"]
