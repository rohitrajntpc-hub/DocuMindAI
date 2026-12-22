from decimal import Decimal

from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields
from app.validation.invoice import parse_money, valid_gstin, validate


def field(value: str) -> ExtractedValue:
    return ExtractedValue(value=value, evidence=Evidence(page=1, snippet=value, confidence=1))


def test_money_is_decimal_and_has_currency_scale() -> None:
    assert parse_money("₹1,23,456.78") == Decimal("123456.78")
    assert parse_money("100.999") is None
    assert parse_money("10,1") is None
    assert parse_money("NaN") is None


def test_gstin_checksum_known_example() -> None:
    assert valid_gstin("33AAACC1206D1ZN")
    assert not valid_gstin("33AAACC1206D1ZM")
    assert not valid_gstin("GST")


def test_invoice_validation_flags_mismatches() -> None:
    facts = validate(
        InvoiceFields(
            vendor_name=field("Example"),
            invoice_number=field("A-1"),
            invoice_date=field("2026-12-21"),
            due_date=field("2026-12-20"),
            subtotal=field("100"),
            total=field("110"),
            tax_amount=field("18"),
            cgst=field("8"),
            sgst=field("8"),
            currency=field("INR"),
        ),
        "IN",
    )
    assert facts.total == Decimal("110.00")
    assert {"due_before_invoice", "tax_mismatch", "total_mismatch"} <= {
        issue.code for issue in facts.issues
    }


def test_line_items_flag_invalid_numbers_without_changing_source() -> None:
    fields = InvoiceFields.model_validate(
        {
            "line_items": [
                {
                    "quantity": field("unknown"),
                    "unit_price": field("10.001"),
                    "total": field("99.999"),
                }
            ],
        }
    )
    before = fields.model_dump()
    facts = validate(fields, "IN")
    assert {issue.field for issue in facts.issues} >= {
        "line_items.1.quantity",
        "line_items.1.unit_price",
        "line_items.1.total",
    }
    assert fields.model_dump() == before


def test_incomplete_financial_inputs_report_checks_that_cannot_run() -> None:
    fields = InvoiceFields(
        invoice_date=field("2025-03-15"),
        total=field("125.00"),
        currency=field("INR"),
    )
    facts = validate(fields, "IN")
    missing = {issue.field for issue in facts.issues if issue.code == "field_missing"}
    assert missing >= {"subtotal", "tax_amount", "vendor_gstin", "due_date"}
    assert not {issue.code for issue in facts.issues} & {
        "gstin_checksum", "due_before_invoice", "tax_mismatch", "total_mismatch",
    }
    assert facts.total == Decimal("125.00")
    assert fields.tax_amount is None
