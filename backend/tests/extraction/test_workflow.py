from pathlib import Path
from shutil import which

import httpx
import pymupdf
import pytest
from PIL import Image, ImageDraw, ImageFont

from app.extraction.providers import LocalProvider
from app.extraction.schema import InvoiceFields
from app.extraction.text import ExtractionError
from app.extraction.workflow import run

INVOICE = (
    "INVOICE\nVendor: Example Supplies\nInvoice Number: INV-101\n"
    "Subtotal: 100.00\nTax Amount: 18.00\nTotal: 118.00"
)


def create_pdf(path: Path, text: str) -> None:
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((50, 50), text)
        document.save(path)


def test_digital_pdf_has_page_evidence(tmp_path: Path) -> None:
    path = tmp_path / "invoice.pdf"
    create_pdf(path, INVOICE)
    output = run(path, "application/pdf", LocalProvider())
    assert output["document_type"] == "invoice"
    assert output["fields"].total is not None
    assert output["fields"].total.value == "118.00"
    assert output["fields"].total.evidence.snippet == "Total: 118.00"
    assert output["fields"].total.evidence.page == 1
    assert output["fields"].vendor_gstin is None


def test_provider_timeout_keeps_local_evidence(tmp_path: Path) -> None:
    class Down:
        name = "mocked-llm"

        def extract(self, pages: list[str]) -> InvoiceFields:
            raise httpx.ReadTimeout("simulated timeout")

    path = tmp_path / "invoice.pdf"
    create_pdf(path, INVOICE)
    output = run(path, "application/pdf", Down())
    assert output["provider"] == "local"
    assert output["notes"] == "provider_unavailable"
    assert output["fields"].total is not None


def test_corrupted_pdf_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "invalid.pdf"
    path.write_bytes(b"%PDF-1.7\nMissing pages")
    with pytest.raises(ExtractionError, match="invalid_pdf"):
        run(path, "application/pdf", LocalProvider())


def test_scanned_pdf_and_image_go_through_ocr(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    image_path = tmp_path / "scan.png"
    image = Image.new("RGB", (200, 140), "white")
    image.save(image_path)
    path = tmp_path / "scan.pdf"
    image.save(path, "PDF")
    calls: list[str] = []

    def fake_ocr(candidate: Path) -> str:
        assert candidate.is_file()
        calls.append(candidate.name)
        return INVOICE

    monkeypatch.setattr("app.extraction.text.run_ocr", fake_ocr)
    for file, mime in ((image_path, "image/png"), (path, "application/pdf")):
        result = run(file, mime, LocalProvider())
        assert result["fields"].invoice_number is not None
    assert calls == ["image.png", "page.png"]


@pytest.mark.skipif(which("tesseract") is None, reason="Tesseract is installed in the worker image")
def test_real_ocr_on_rendered_invoice(tmp_path: Path) -> None:
    image = Image.new("RGB", (740, 340), "white")
    drawing = ImageDraw.Draw(image)
    default_font = ImageFont.load_default(size=25)
    drawing.multiline_text((25, 25), INVOICE, fill="black", font=default_font, spacing=10)
    path = tmp_path / "real-scan.png"
    image.save(path)
    result = run(path, "image/png", LocalProvider())
    assert result["document_type"] == "invoice"
    assert result["fields"].total is not None
    assert result["fields"].total.value == "118.00"


def test_gemini_null_candidate_falls_back_to_local(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.extraction.providers import GeminiProvider

    path = tmp_path / "invoice.pdf"
    create_pdf(path, INVOICE)

    def reply(*args: object, **kwargs: object) -> httpx.Response:
        return httpx.Response(
            200, json={"candidates": [None]}, request=httpx.Request("POST", "https://example.com")
        )

    monkeypatch.setattr(httpx, "post", reply)
    result = run(path, "application/pdf", GeminiProvider("test-key", "test-model", str))
    assert result["provider"] == "local"
    assert result["notes"] == "provider_invalid_response"
    assert result["fields"].total is not None


@pytest.mark.parametrize(
    ("heading", "category"),
    [
        ("TAX INVOICE", "invoice"),
        ("PURCHASE ORDER", "purchase_order"),
        ("PAYMENT RECEIPT", "receipt"),
        ("SERVICE AGREEMENT", "contract"),
        ("MEETING MINUTES", "unclassified"),
    ],
)
def test_pipeline_classifies_supported_document_headings(
    tmp_path: Path, heading: str, category: str
) -> None:
    path = tmp_path / "document.pdf"
    with pymupdf.open() as document:
        document.new_page().insert_text((50, 50), f"{heading}\nVendor: Document Fixture")
        document.save(path)
    result = run(path, "application/pdf", LocalProvider())
    assert result["document_type"] == category
    if category != "invoice":
        expected = (
            "unclassified_needs_human_review" if category == "unclassified" else "manual_review"
        )
        assert result["notes"] == expected
    if category in {"invoice", "receipt", "unclassified"}:
        assert result["fields"].vendor_name is not None
    else:
        assert result["fields"].vendor_name is None


def test_local_invoice_table_preserves_values_and_source_evidence(tmp_path: Path) -> None:
    path = tmp_path / "table.pdf"
    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text(
            (45, 45),
            "INVOICE\nVendor: Example Supplies\n"
            "Description | Qty | Unit Price | Amount\n"
            "A4 paper | 2 | 12.50 | 25.00\n"
            "Ink | 1 | 17.25 | 17.25\n"
            "Subtotal: 42.25",
        )
        document.save(path)
    result = run(path, "application/pdf", LocalProvider())
    lines = result["fields"].line_items
    assert lines is not None
    assert [item.description.value for item in lines if item.description] == ["A4 paper", "Ink"]
    assert lines[0].quantity is not None and lines[0].quantity.value == "2"
    assert lines[0].unit_price is not None and lines[0].unit_price.value == "12.50"
    assert lines[0].total is not None and lines[0].total.value == "25.00"
    assert lines[0].total.evidence.page == 1
    assert "A4 paper | 2 | 12.50 | 25.00" in lines[0].total.evidence.snippet


def test_invoice_recognizes_billing_labels_packed_by_ocr(tmp_path: Path) -> None:
    path = tmp_path / "billing.pdf"
    create_pdf(
        path,
        "Commercial invoice\nSupplier: Fixture Trading Invoice ID: QZ-812\n"
        "Issued on: 2025-11-09 Payment due: 2025-11-02\nCurrency: INR\n"
        "Subtotal: 300.00\nTax Amount: 54.00\nAmount due: 366.75",
    )
    output = run(path, "application/pdf", LocalProvider())
    assert output["document_type"] == "invoice"
    fields = output["fields"]
    assert fields.vendor_name and fields.vendor_name.value == "Fixture Trading"
    assert fields.invoice_number and fields.invoice_number.value == "QZ-812"
    assert fields.invoice_date and fields.invoice_date.value == "2025-11-09"
    assert fields.due_date and fields.due_date.value == "2025-11-02"
    assert fields.total and fields.total.value == "366.75"
    assert fields.invoice_number.evidence.snippet == "Invoice ID: QZ-812"


def test_digital_receipt_extracts_fields_without_an_invoice_number(tmp_path: Path) -> None:
    path = tmp_path / "receipt.pdf"
    create_pdf(
        path,
        "PAYMENT RECEIPT\nVendor: Fixture Shop\nDate: 2025-04-06\n"
        "Description | Qty | Unit Price | Amount\nSoap | 2 | 4.25 | 8.50\n"
        "Subtotal: 8.50\nTax: 0.50\nTotal: 9.00\nCurrency: USD",
    )
    result = run(path, "application/pdf", LocalProvider())
    assert result["document_type"] == "receipt"
    assert result["notes"] == "manual_review"
    fields = result["fields"]
    assert fields.total and fields.total.value == "9.00"
    assert fields.vendor_name and fields.vendor_name.value == "Fixture Shop"
    assert fields.line_items is not None and len(fields.line_items) == 1
    assert fields.invoice_number is None


def test_invoice_metadata_can_identify_a_document_without_a_title(tmp_path: Path) -> None:
    path = tmp_path / "metadata.pdf"
    create_pdf(
        path,
        "Invoice no: ZX-920\nDate of issue: 2025-04-09\nSeller: Fixture Company\n"
        "Net amount: 410.00\nVAT: 50.00\nBalance payable: 460.00",
    )
    result = run(path, "application/pdf", LocalProvider())
    assert result["document_type"] == "invoice"
    number = result["fields"].invoice_number
    assert number is not None and number.value == "ZX-920"

@pytest.mark.parametrize("invoice_label", ["Invoice # ZX-545", "Invoice number ZX-545"])
def test_invoice_identifies_explicit_id_without_a_colon(tmp_path: Path, invoice_label: str) -> None:
    path = tmp_path / "billing.pdf"
    create_pdf(path, f"Fixture Billing\n{invoice_label}\nDate : 2026-02-12\nTotal : 25.00")
    output = run(path, "application/pdf", LocalProvider())
    assert output["document_type"] == "invoice"
    assert output["fields"].invoice_number is not None
    assert output["fields"].invoice_number.value == "ZX-545"
