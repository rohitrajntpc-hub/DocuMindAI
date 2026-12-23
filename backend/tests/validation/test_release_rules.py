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

@pytest.mark.parametrize(("confidence", "severity"), [(0.40, "warning"), (0.95, "error")])
def test_line_arithmetic_preserves_values_and_respects_amount_confidence(confidence, severity):
    fields = LocalProvider().extract([
        BASE + "\nSubtotal: 20.00\nTax: 0.00\nTotal: 20.00\n"
        "Description | Qty | Unit Price | Amount\nWidget | 2 | 10.00 | 10.00"
    ])
    line = fields.line_items[0]
    line.total.evidence.confidence = confidence
    original = fields.model_dump_json()
    issues = validate(fields, "IN").issues
    mismatch = next(issue for issue in issues if issue.code == "line_mismatch")
    assert mismatch.severity == severity
    if severity == "warning":
        assert "human review" in mismatch.reason.lower()
    assert fields.model_dump_json() == original

def test_ocr_variants_that_disagree_on_quantity_require_review(tmp_path, monkeypatch):
    from PIL import Image

    from app.extraction.workflow import run

    path = tmp_path / "scan.png"
    Image.new("RGB", (320, 240), "white").save(path)

    def tesseract(path, mode, timeout, *, tsv=True):
        if not tsv:
            return ""
        # Each OCR candidate recognizes the same row label but reads a different quantity.
        tesseract.calls += 1
        quantity = "2" if tesseract.calls == 1 else "1"
        score = "96" if tesseract.calls == 1 else "90"
        lines = [
            ["INVOICE"], ["Vendor:", "Example"], ["Invoice", "Number:", "SCAN-1"],
            ["Invoice", "Date:", "2026-03-01"], ["Currency:", "USD"], ["Subtotal:", "10.00"],
            ["Tax:", "0.00"], ["Total:", "10.00"], ["Widget", "W-01", quantity, "10.00", "10.00"],
        ]
        return "header\n" + "\n".join(
            f"5\t1\t1\t0\t{i}\t{j}\t0\t0\t1\t1\t{score}\t{token}"
            for i, line in enumerate(lines, start=1)
            for j, token in enumerate(line, start=1)
        )

    tesseract.calls = 0
    monkeypatch.setattr("app.extraction.text._tesseract", tesseract)

    class FixtureProvider:
        name = "fixture"
        def extract(self, pages):
            from app.extraction.schema import Evidence, ExtractedValue, LineItem

            result = LocalProvider().extract(pages)
            snippet = "Widget W-01 2 10.00 10.00"
            evidence = Evidence(page=1, snippet=snippet, confidence=1)
            result.line_items = [LineItem(
                quantity=ExtractedValue(value="2", evidence=evidence),
                unit_price=ExtractedValue(value="10.00", evidence=evidence),
                total=ExtractedValue(value="10.00", evidence=evidence),
            )]
            return result

    fields = run(path, "image/png", FixtureProvider())["fields"]
    issue = next(issue for issue in validate(fields, "US").issues if issue.code == "line_mismatch")
    assert issue.severity == "warning"
    assert fields.line_items[0].quantity.value == "2"
    assert fields.line_items[0].total.value == "10.00"
