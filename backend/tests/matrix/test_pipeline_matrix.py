import json
from io import BytesIO

import httpx
import pymupdf
import pytest
from celery.exceptions import SoftTimeLimitExceeded
from matrix_support import field, identity, seed_org
from PIL import Image
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.documents.service import upload
from app.extraction import tasks, text
from app.extraction.models import ExtractionResult, ProcessingJob
from app.extraction.providers import GeminiProvider, LocalProvider, redact
from app.extraction.schema import InvoiceFields
from app.extraction.workflow import run
from app.identity.security import utcnow
from scripts.seed_demo import invoice_pdf, render

pytestmark = [pytest.mark.extraction_matrix, pytest.mark.pipeline, pytest.mark.edge]


@pytest.mark.parametrize(
    ("name", "line", "value"),
    [
        ("vendor_gstin", "GSTIN: 33AAACC1206D1ZN", "33AAACC1206D1ZN"),
        ("due_date", "Due Date: 2026-10-30", "2026-10-30"),
        ("po_number", "PO No: QA-302", "QA-302"),
        ("subtotal", "Sub total: 144.55", "144.55"),
        ("tax_amount", "Total Tax: 14.25", "14.25"),
        ("igst", "IGST: 22.50", "22.50"),
        ("payment_terms", "Payment Terms: NET 15", "NET 15"),
        ("vendor_name", "Vendor Name: Synthetic Goods", "Synthetic Goods"),
    ],
)
def test_pipeline_later_page_fields_preserve_exact_evidence(tmp_path, name, line, value) -> None:
    path = tmp_path / "multipage.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((20, 30), "INVOICE\nSynthetic document with continuation page")
        pdf.new_page().insert_text((20, 30), f"{line}\nSupporting synthetic invoice narration")
        pdf.save(path)
    item = getattr(run(path, "application/pdf", LocalProvider())["fields"], name)
    assert item.value == value
    assert item.evidence.page == 2 and item.evidence.snippet == line


@pytest.mark.parametrize("fixture", ["blank", "encrypted", "page-limit"])
def test_pipeline_pdf_edge_documents_use_expected_domain_outcome(
    tmp_path, monkeypatch, fixture
) -> None:
    path = tmp_path / "edge.pdf"
    with pymupdf.open() as pdf:
        for _ in range(51 if fixture == "page-limit" else 1):
            pdf.new_page()
        if fixture == "encrypted":
            pdf.save(path, encryption=pymupdf.PDF_ENCRYPT_AES_128, user_pw="synthetic-fixture")
        else:
            pdf.save(path)
    calls = []
    monkeypatch.setattr(text, "run_ocr", lambda image: calls.append(image.exists()) or "")
    if fixture == "blank":
        assert text.extract_pdf(path) == [""]
        assert calls == [True]
    else:
        expected = "encrypted_pdf" if fixture == "encrypted" else "page_limit"
        with pytest.raises(text.ExtractionError, match=expected):
            text.extract_pdf(path)
        assert calls == []


def test_pipeline_rotated_jpeg_is_normalized_before_ocr(tmp_path, monkeypatch) -> None:
    path = tmp_path / "rotate.jpg"
    exif = Image.Exif()
    exif[274] = 6
    Image.new("RGB", (80, 40), "white").save(path, exif=exif)

    def inspect(prepared):
        with Image.open(prepared) as image:
            assert image.mode == "L"
            assert image.size == (40, 80)
        return "INVOICE"

    monkeypatch.setattr(text, "run_ocr", inspect)
    assert text.extract_text(path, "image/jpeg") == ["INVOICE"]


def test_pipeline_degraded_invoice_raster_runs_real_ocr(tmp_path) -> None:
    path = tmp_path / "scan.png"
    path.write_bytes(render(invoice_pdf(17), degraded=True))
    result = run(path, "image/png", LocalProvider())
    assert result["document_type"] == "invoice"
    assert result["fields"].invoice_number is not None
    assert result["fields"].invoice_number.value == "DEMO-017"


@pytest.mark.parametrize(
    "case",
    [
        "invalid-json",
        "unknown-field",
        "numeric-money",
        "timeout",
        "missing",
        "unsupported-page",
        "unsupported-snippet",
    ],
)
def test_pipeline_mocked_gemini_rejects_invalid_output_and_preserves_supported_evidence(
    tmp_path, monkeypatch, case
) -> None:
    path = tmp_path / "gemini.pdf"
    path.write_bytes(invoice_pdf(22))
    supported = {
        "value": "1180.00",
        "evidence": {"page": 1, "snippet": "Total: 1180.00", "confidence": 0.9},
    }
    payload = {"total": supported.copy()}
    if case == "unknown-field":
        payload["unrequested"] = "invented"
    if case == "numeric-money":
        payload["total"]["value"] = 1180
    if case == "unsupported-page":
        payload["total"]["evidence"] = {**supported["evidence"], "page": 2}
    if case == "unsupported-snippet":
        payload["total"] = {
            "value": "999.00",
            "evidence": {"page": 1, "snippet": "Total: 999.00", "confidence": 1},
        }
    posted = []

    def post_mock(url, **kwargs):
        posted.append(kwargs["json"]["generationConfig"]["responseMimeType"])
        if case == "timeout":
            raise httpx.ReadTimeout("synthetic timeout")
        data = "{" if case == "invalid-json" else json.dumps(payload)
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"candidates": [{"content": {"parts": [{"text": data}]}}]},
        )

    monkeypatch.setattr(httpx, "post", post_mock)
    monkeypatch.setattr("app.extraction.providers.sleep", lambda delay: None)
    result = run(path, "application/pdf", GeminiProvider("synthetic", "fixture", redact))
    assert posted == ["application/json"] * (3 if case == "timeout" else 1)
    if case in {"invalid-json", "unknown-field", "numeric-money", "timeout"}:
        outcome = {
            "invalid-json": "provider_invalid_json", "unknown-field": "provider_invalid_fields",
            "numeric-money": "provider_invalid_fields", "timeout": "provider_timeout",
        }
        assert result["provider"] == "local" and result["notes"] == outcome[case]
        assert result["fields"].total.value == "1180.00"
    elif case == "missing":
        assert result["provider"] == "gemini"
        assert result["fields"].vendor_gstin is None and result["fields"].total.value == "1180.00"
    else:
        assert result["provider"] == "gemini" and result["fields"].total is None


@pytest.mark.parametrize(
    ("case", "state", "code"),
    [
        ("success", "completed", None),
        ("soft-limit", "queued", "processing_timeout"),
        ("io", "queued", "processing_timeout"),
        ("invalid-document", "failed", "invalid_pdf"),
        ("unexpected", "queued", "processing_error"),
        ("last-attempt", "failed", "processing_timeout"),
        ("ocr-timeout", "queued", "ocr_timeout"),
        ("ocr-timeout-exhausted", "failed", "ocr_timeout"),
    ],
)
def test_pipeline_worker_terminal_or_retry_transition_keeps_document_consistent(
    database, settings, tmp_path, monkeypatch, case, state, code
) -> None:
    settings.document_storage = tmp_path
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        user, _ = identity(db, org, settings)
        document = upload(db, settings, org.id, user.id, "worker.pdf", BytesIO(invoice_pdf(25)))
        job = db.scalar(select(ProcessingJob))
        if case in {"last-attempt", "ocr-timeout-exhausted"}:
            job.attempts = 2
            db.commit()
        identity_ = job.id
    monkeypatch.setattr(tasks, "engine", lambda: database)
    monkeypatch.setattr(tasks, "Settings", lambda: settings)

    if case.startswith("ocr-timeout"):

        def timeout(*args, **kwargs):
            raise text.subprocess.TimeoutExpired("tesseract", text.OCR_TIMEOUT)

        monkeypatch.setattr(text.subprocess, "run", timeout)

    def work(path, mime, provider):
        assert path.is_file() and isinstance(provider, LocalProvider)
        if case.startswith("ocr-timeout"):
            image = tmp_path / "timeout.png"
            Image.new("L", (40, 30), "white").save(image)
            text.run_ocr(image)
        error = {
            "soft-limit": SoftTimeLimitExceeded(),
            "io": OSError("Synthetic issue"),
            "invalid-document": text.ExtractionError("invalid_pdf"),
            "unexpected": RuntimeError(),
            "last-attempt": OSError("Synthetic retry exhausted"),
        }.get(case)
        if error:
            raise error
        return {
            "document_type": "invoice",
            "provider": "local",
            "fields": InvoiceFields(total=field("1180.00")),
        }

    monkeypatch.setattr(tasks, "run", work)
    before = utcnow()
    tasks.process(str(identity_), str(org.id))
    with Session(database) as db:
        saved = db.get_one(ProcessingJob, identity_)
        assert saved.status == state and saved.error_code == code
        assert saved.lease_id is None
        assert (saved.completed_at is None) is (state == "queued")
        if state == "queued":
            assert saved.available_at >= before and (saved.available_at - before).seconds >= 20
        assert db.get_one(Document, document.id).status == (
            "needs_review" if state == "completed" else state
        )
        assert (db.scalar(select(ExtractionResult)) is not None) is (state == "completed")


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("Item | Quantity | Unit Cost | Total\nPencils | 2 | 01.20 | 2.40", "01.20"),
        ("Description\tQty\tRate\tAmount\nPens\t1\t04.25\t4.25", "04.25"),
        ("Foo | Qty | Unit Price | Amount\nPens | 1 | 4.25 | 4.25", None),
        ("Description | Qty | Unit Price | Amount\nTotal is unavailable", None),
    ],
)
def test_pipeline_local_table_requires_supported_headers_and_keeps_visible_price(
    content, expected
) -> None:
    result = LocalProvider().extract(["INVOICE\n" + content])
    if expected is None:
        assert result.line_items is None
    else:
        assert result.line_items[0].unit_price.value == expected
        assert expected in result.line_items[0].unit_price.evidence.snippet
