import pytest

from app.extraction.providers import LocalProvider
from app.validation.invoice import validate

BASE = "INVOICE\nVendor: QA Parts\nInvoice Number: R-01\nInvoice Date: 2026-04-10\nCurrency: INR"


def analyze(text):
    fields = LocalProvider().extract([BASE + "\n" + text])
    original = fields.model_dump_json()
    issues = {issue.code: issue.severity for issue in validate(fields, "IN").issues}
    assert fields.model_dump_json() == original
    return issues


@pytest.mark.parametrize(
    ("tax", "amount", "flagged"), [("5.00", "105.00", True), ("18.00", "118.00", False)]
)
def test_printed_gst_rate_matches_whole_invoice_tax(tax, amount, flagged):
    issues = analyze(f"Subtotal: 100.00\nTax Amount: {tax}\nTotal: {amount}\nGST Rate: 18%")
    assert ("gst_rate_mismatch" in issues) == flagged


@pytest.mark.parametrize(
    ("words", "flagged"),
    [
        ("One rupee only", True),
        ("One hundred rupees and twenty paise only", False),
        ("As agreed", False),
    ],
)
def test_supported_amount_in_words_matches_figures_only_when_readable(words, flagged):
    issues = analyze(f"Subtotal: 100.20\nTax Amount: 0.00\nTotal: 100.20\nAmount in words: {words}")
    assert ("amount_words_mismatch" in issues) == flagged


def test_ocr_format_findings_are_advisory_and_arithmetic_remains_blocking():
    malformed = analyze("Subtotal: 100.00\nTax Amount: 0.00\nTotal: 1O0.00\nGSTIN: 27MISSPELLED0Z7")
    assert malformed["invalid_money"] == "warning"
    assert malformed["gstin_checksum"] == "warning"
    inconsistent = analyze("Subtotal: 100.00\nTax Amount: 0.00\nTotal: 102.00")
    assert inconsistent["total_mismatch"] == "error"


def test_unreadable_line_amount_and_quantity_are_advisory():
    issues = analyze(
        "Subtotal: 10.00\nTax Amount: 0.00\nTotal: 10.00\n"
        "Description | Qty | Unit Price | Amount\nWidget | unreadable | 1O.00 | 10.OO"
    )
    assert issues["invalid_quantity"] == "warning"
    assert issues["invalid_money"] == "warning"
