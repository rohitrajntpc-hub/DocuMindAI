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
    assert result["notes"] == "provider_unavailable"
    assert result["fields"].total is not None


@pytest.mark.parametrize(
    ("heading", "category"),
    [
        ("TAX INVOICE", "invoice"),
        ("PURCHASE ORDER", "purchase_order"),
        ("PAYMENT RECEIPT", "receipt"),
        ("SERVICE AGREEMENT", "contract"),
        ("MEETING MINUTES", "other"),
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
    if category == "invoice":
        assert result["fields"].vendor_name is not None
    else:
        assert result["notes"] == "manual_review"
        assert result["fields"].vendor_name is None
