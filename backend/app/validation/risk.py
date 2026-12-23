from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.extraction.schema import LOW_CONFIDENCE, InvoiceFields
from app.validation.invoice import Issue

RiskLevel = Literal["low", "medium", "high"]


class RiskAssessment(BaseModel):
    level: RiskLevel
    reasons: list[str]


def assess(
    issues: list[Issue],
    duplicate_confidence: Decimal | None,
    fields: InvoiceFields,
    new_vendor: bool,
) -> RiskAssessment:
    high = []
    medium = []
    codes = {issue.code for issue in issues}
    if any(issue.severity == "error" for issue in issues):
        high.append("Validation errors require review.")
    if duplicate_confidence == 1:
        high.append("An exact duplicate was found.")
    elif duplicate_confidence is not None:
        medium.append("A potential duplicate was found.")
    if "gstin_checksum" in codes:
        medium.append("GSTIN transcription or checksum needs review.")
    if any(
        issue.severity == "error"
        and issue.code in {"total_mismatch", "subtotal_mismatch", "line_mismatch", "tax_mismatch"}
        for issue in issues
    ):
        high.append("Invoice amounts do not reconcile.")
    if "po_discrepancy" in codes:
        medium.append("Purchase order matching reported a discrepancy.")
    if any(issue.severity == "warning" and issue.code != "po_discrepancy" for issue in issues):
        medium.append("Validation warnings require review.")
    data = fields.model_dump()
    line_items = data.pop("line_items") or []
    low_confidence = [
        name
        for name, field in data.items()
        if field is not None and field["evidence"]["confidence"] < LOW_CONFIDENCE
    ]
    if any(
        field is not None and field["evidence"]["confidence"] < LOW_CONFIDENCE
        for line in line_items
        for field in line.values()
    ):
        low_confidence.append("line items")
    if low_confidence:
        names = ", ".join(name.replace("_", " ") for name in sorted(low_confidence))
        medium.append(f"Low extraction confidence: {names}.")
    if new_vendor:
        medium.append("Vendor is not in this organization's register.")
    level: RiskLevel = "high" if high else "medium" if medium else "low"
    return RiskAssessment(level=level, reasons=high + medium)
