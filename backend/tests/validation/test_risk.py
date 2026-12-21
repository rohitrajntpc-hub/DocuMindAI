from decimal import Decimal

import pytest

from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields, LineItem
from app.validation.invoice import Issue
from app.validation.risk import assess


@pytest.mark.parametrize(
    ("issues", "duplicate", "confidence", "new_vendor", "level", "reason"),
    [
        ([], None, 0.9, False, "low", None),
        ([("date", "error")], None, 0.9, False, "high", "Validation errors"),
        ([("date", "warning")], None, 0.9, False, "medium", "Validation warnings"),
        ([], Decimal("1.000"), 0.9, False, "high", "exact duplicate"),
        ([], Decimal("0.750"), 0.9, False, "medium", "potential duplicate"),
        ([("po_discrepancy", "warning")], None, 0.9, False, "medium", "Purchase order"),
        ([], None, 0.64, False, "medium", "Low extraction confidence"),
        ([], None, 0.65, False, "low", None),
        ([("gstin_checksum", "error")], None, 0.9, False, "high", "GSTIN"),
        ([("total_mismatch", "error")], None, 0.9, False, "high", "do not reconcile"),
        ([], None, 0.9, True, "medium", "Vendor is not"),
    ],
)
def test_risk_rules(issues, duplicate, confidence, new_vendor, level, reason) -> None:
    field = ExtractedValue(
        value="Example",
        evidence=Evidence(page=1, snippet="Example", confidence=confidence),
    )
    result = assess(
        [Issue(code, "field", severity, "fixture") for code, severity in issues],
        duplicate,
        InvoiceFields(vendor_name=field),
        new_vendor,
    )
    assert result.level == level
    if reason:
        assert any(reason in item for item in result.reasons)
    else:
        assert result.reasons == []


def test_high_risk_keeps_lower_priority_reasons_and_checks_line_fields() -> None:
    amount = ExtractedValue(
        value="18.00", evidence=Evidence(page=1, snippet="18.00", confidence=0.2)
    )
    result = assess([], Decimal("1"), InvoiceFields(line_items=[LineItem(total=amount)]), True)
    assert result.level == "high"
    assert len(result.reasons) == 3
    assert any("line items" in reason for reason in result.reasons)
