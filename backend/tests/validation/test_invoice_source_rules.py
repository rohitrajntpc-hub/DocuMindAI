"""Independent extraction and validation regressions for source-backed invoice rules."""

import pytest

from app.extraction.providers import LocalProvider
from app.validation.invoice import validate

BASE = """INVOICE
Vendor: Synthetic Components
Invoice Number: NEW-901
Invoice Date: 2026-02-10
Due Date: 2026-03-10
Currency: {currency}
Subtotal: {subtotal}
Tax Amount: 0.00
Total: {total}
{additional}
Description | Qty | Unit Price | Amount
{lines}
"""


def codes(
    lines="Parts | 2 | 4.00 | 8.00", *, currency="INR", total="8.00", subtotal="8.00", additional=""
):
    fields = LocalProvider().extract(
        [
            BASE.format(
                lines=lines,
                currency=currency,
                total=total,
                subtotal=subtotal,
                additional=additional,
            )
        ]
    )
    snapshot = fields.model_dump()
    result = validate(fields, "IN")
    assert fields.model_dump() == snapshot
    return {issue.code for issue in result.issues}


@pytest.mark.parametrize(
    ("declared", "printed", "mismatch"),
    [
        ("half up", "8.00", True),
        ("half up", "8.01", False),
        ("half even", "8.00", False),
        ("", "8.00", False),
    ],
)
def test_declared_rounding_controls_line_check(declared, printed, mismatch):
    label = f"Line rounding: {declared}" if declared else ""
    observed = codes(
        f"Parts | 0.5 | 16.01 | {printed}", total=printed, subtotal=printed, additional=label
    )
    assert ("line_mismatch" in observed) == mismatch


def test_zero_quantity_flag_even_when_extending_to_zero():
    assert "zero_quantity" in codes("Gift | 0.000 | 1.45 | 0.00", total="0.00", subtotal="0.00")


def test_negative_line_is_warned_even_when_arithmetic_matches():
    assert "negative_line" in codes("Discount | 2 | -1.00 | -2.00", total="-2.00", subtotal="-2.00")


@pytest.mark.parametrize(
    ("currency", "total", "mismatch"),
    [
        ("INR", "$8.00", True),
        ("USD", "£8.00", True),
        ("CAD", "$8.00", False),
        ("GBP", "£8.00", False),
        ("GBP", "EUR 8.00", True),
    ],
)
def test_explicit_currency_prefix_matches_invoice(currency, total, mismatch):
    assert ("currency_symbol_mismatch" in codes(currency=currency, total=total)) == mismatch


@pytest.mark.parametrize(
    ("section", "mismatch"),
    [
        ("Supplier state: Karnataka", True),
        ("Supplier state code: 29", True),
        ("Supplier state: Maharashtra", False),
        ("Ship to state: Karnataka", False),
    ],
)
def test_supplier_state_is_compared_only_to_supplier_gstin(section, mismatch):
    additional = "GSTIN: 27AAPFU0939F1ZV\n" + section
    assert ("gstin_state_mismatch" in codes(additional=additional)) == mismatch


@pytest.mark.parametrize(
    ("rows", "duplicate"),
    [
        ("Line 07 - Washer | 1 | 4.00 | 4.00\nLine #007: Gasket | 1 | 4.00 | 4.00", True),
        ("Washer | 1 | 4.00 | 4.00\nWasher | 1 | 4.00 | 4.00", False),
        ("Line 01 - Washer | 1 | 4.00 | 4.00\nLine 02 - Washer | 1 | 4.00 | 4.00", False),
    ],
)
def test_only_duplicate_explicit_line_numbers_are_flagged(rows, duplicate):
    assert ("duplicate_line" in codes(rows)) == duplicate
