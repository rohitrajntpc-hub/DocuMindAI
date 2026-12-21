from datetime import date
from decimal import Decimal

import pytest
from matrix_support import field, invoice

from app.extraction.schema import LineItem
from app.validation.invoice import parse_date, parse_money, valid_gstin, validate

pytestmark = [pytest.mark.finance_matrix, pytest.mark.financial, pytest.mark.edge]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("  USD 1,234.50  ", "1234.50"),
        ("EUR 1.2", "1.20"),
        ("GBP 42", "42.00"),
        ("-120.45", "-120.45"),
        ("$-19.10", "-19.10"),
        ("0", "0.00"),
        ("0001.00", "1.00"),
        ("£0.01", "0.01"),
        ("9,99,999.99", "999999.99"),
        ("9999999999999999.99", "9999999999999999.99"),
        ("12,345,678.90", "12345678.90"),
        ("-9999999999999999.99", "-9999999999999999.99"),
    ],
)
def test_financial_supported_money_formats_keep_exact_decimal_scale(source, expected) -> None:
    amount = parse_money(source)
    assert isinstance(amount, Decimal)
    assert amount == Decimal(expected)
    assert amount.as_tuple().exponent == -2


@pytest.mark.parametrize(
    "source",
    [
        "10000000000000000.00",
        "-10000000000000000.00",
        "1.001",
        "1e3",
        "1,23,45.00",
        "12 34",
        "USD EUR 12",
        "1.0.0",
    ],
)
def test_financial_invalid_money_stays_unmodified_and_creates_issue(source: str) -> None:
    fields = invoice(total=source)
    before = fields.model_dump_json()
    result = validate(fields, "IN")
    assert parse_money(source) is None and result.total is None
    assert ("invalid_money", "total") in {(item.code, item.field) for item in result.issues}
    assert fields.model_dump_json() == before


@pytest.mark.parametrize(
    ("source", "india", "expected"),
    [
        ("03/04/2026", True, date(2026, 4, 3)),
        ("03/04/2026", False, date(2026, 3, 4)),
        ("29-02-2024", True, date(2024, 2, 29)),
        ("2026-02-29", True, None),
        ("23/04/2026", False, None),
    ],
)
def test_financial_date_parser_applies_locale_and_real_calendar(source, india, expected) -> None:
    assert parse_date(source, india) == expected


@pytest.mark.parametrize(
    ("gstin", "valid"),
    [
        (" 33aaacc1206d1zn ", True),
        ("33AAACC1206D1ZN0", False),
        ("33AAACC1206D0ZN", False),
        ("33AAACC1206D1XN", False),
        ("33AAACC1206D1Z0", False),
    ],
)
def test_financial_gstin_rejects_invalid_entity_marker_checksum_and_length(gstin, valid) -> None:
    assert valid_gstin(gstin) is valid


@pytest.mark.parametrize(
    ("changes", "expected"),
    [
        ({"subtotal": "50.00", "tax_amount": "5.00", "total": "54.99"}, "total_mismatch"),
        ({"cgst": "2.51", "sgst": "2.50"}, "tax_mismatch"),
        ({"cgst": "1", "sgst": "1", "igst": "3"}, "mixed_gst"),
        ({"due_date": "2025-12-31"}, "due_before_invoice"),
        ({"currency": "INR5"}, "currency_format"),
        ({"invoice_number": "@$$"}, "invoice_number"),
    ],
)
def test_financial_inconsistent_invoice_surfaces_warning_without_rewriting_source(
    changes, expected
) -> None:
    fields = invoice(**changes)
    source = fields.model_dump_json()
    result = validate(fields, "IN")
    assert any(issue.code == expected and issue.reason for issue in result.issues)
    assert fields.model_dump_json() == source
    assert result.total == Decimal(changes.get("total", "55.00"))


@pytest.mark.parametrize(
    ("quantity", "price", "total", "expected"),
    [
        ("0.5", "0.03", "0.02", False),
        ("0.5", "0.05", "0.02", False),
        ("0.5", "0.05", "0.03", True),
        ("1.5", "0.03", "0.04", False),
    ],
)
def test_financial_line_rounding_checks_ties_without_mutating_source(
    quantity, price, total, expected
) -> None:
    fields = invoice()
    fields.line_items = [
        LineItem(quantity=field(quantity), unit_price=field(price), total=field(total))
    ]
    result = validate(fields, "IN")
    assert any(issue.code == "line_mismatch" for issue in result.issues) is expected
    assert fields.line_items[0].total.value == total
