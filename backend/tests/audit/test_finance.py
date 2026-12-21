from decimal import Decimal

from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields, LineItem
from app.validation.invoice import parse_money, validate


def amount(value: str) -> ExtractedValue:
    return ExtractedValue(value=value, evidence=Evidence(page=1, snippet=value, confidence=1))


def test_decimal_half_even_line_comparison_does_not_rewrite_extracted_money() -> None:
    fields = InvoiceFields(
        subtotal=amount("1.00"),
        tax_amount=amount("0.10"),
        cgst=amount("0.02"),
        sgst=amount("0.03"),
        total=amount("1.05"),
        line_items=[
            LineItem(quantity=amount("1.005"), unit_price=amount("1.00"), total=amount("1.00"))
        ],
    )
    before = fields.model_dump()
    facts = validate(fields, "IN")
    assert parse_money("1.005") is None
    assert Decimal("0.10") + Decimal("0.20") == parse_money("0.30")
    issues = {issue.code for issue in facts.issues}
    assert "line_mismatch" not in issues
    assert {"tax_mismatch", "total_mismatch"} <= issues
    assert facts.total == Decimal("1.05")
    assert fields.model_dump() == before
