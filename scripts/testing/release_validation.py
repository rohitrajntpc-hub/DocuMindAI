"""Release replay of 100 independently labeled clean invoices and 25 new faults."""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pymupdf

from app.extraction.providers import LocalProvider
from app.extraction.schema import InvoiceFields
from app.extraction.text import ExtractionError, extract_text
from app.extraction.workflow import run, with_ocr_confidence
from app.validation.invoice import validate
from fresh_faults import gstin

ROOT = Path(sys.argv[1])


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def clean_case(case):
    manifest, run_dir, source, doc = case
    record = load(ROOT / run_dir / "records" / (doc["id"] + ".json"))
    extraction = record.get("extraction") or {}
    selected = extraction.get("document_type") == "invoice" and extraction.get("fields") is not None
    fields = InvoiceFields.model_validate(extraction["fields"]) if selected else None
    classification = extraction.get("document_type")
    refresh_error = None
    if "--refresh-ocr" in sys.argv and (doc.get("mode") == "scanned" or not selected):
        path = ROOT / manifest / doc["file"]
        mime = {".pdf": "application/pdf", ".png": "image/png", ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg"}[path.suffix.lower()]
        try:
            if fields is None:
                result = run(path, mime, LocalProvider())
                classification = result["document_type"]
                selected = classification in {"invoice", "unclassified"}
                fields = result["fields"] if selected else None
            else:
                original = fields
                fields = with_ocr_confidence(original, extract_text(path, mime))
                for before, after in zip(_values(original), _values(fields), strict=True):
                    assert before == after, "Validation replay must preserve extracted values"
        except ExtractionError as error:
            refresh_error = str(error)
    issues = validate(fields, "IN" if doc["bucket"] == "gst_invoice" else "US").issues if fields else []
    return {"id": doc["id"], "source": source, "selected": selected,
            "document_type": classification, "ocr_refresh_error": refresh_error,
            "issues": sorted({(issue.code, issue.severity) for issue in issues})}


def _values(fields):
    data = fields.model_dump()
    lines = data.pop("line_items") or []
    for fields_by_name in (data, *lines):
        for item in fields_by_name.values():
            yield (
                (item["value"], item["evidence"]["page"], item["evidence"]["snippet"])
                if item is not None else None
            )


def clean():
    definitions = [
        ("gemini-100", "gemini-validation-100", "synthetic", 92),
        ("gemini-bucket-extension", "gemini-validation-buckets", "HF", 4),
        ("gemini-fatura", "gemini-validation-fatura", "FATURA", 4),
    ]
    cases = []
    for manifest, run_dir, source, limit in definitions:
        docs = load(ROOT / manifest / "manifest.json")
        if source == "HF":
            docs = [doc for doc in docs if doc.get("audit_bucket") == "HF"]
        cases.extend((manifest, run_dir, source, doc) for doc in docs[:limit])
    start = int(os.environ.get("RELEASE_REPLAY_START", "0"))
    workers = int(os.environ.get("RELEASE_REPLAY_WORKERS", "2"))
    with ThreadPoolExecutor(max_workers=workers) as executor:
        for result in executor.map(clean_case, cases[start:]):
            print(json.dumps(result), flush=True)


def faults():
    fixtures = ROOT / "release-fault-pdfs"
    fixtures.mkdir(exist_ok=True)
    for family in ("gst", "duplicate", "words", "state", "rounding"):
        for case in range(1, 6):
            base = 100 * case
            price = str(base)
            count = "1"
            net = str(base)
            tax = "0.00"
            total = str(base)
            state = "27"
            invoice_notes = []
            code = {"gst":"gst_rate_mismatch", "duplicate":"duplicate_line",
                    "words":"amount_words_mismatch", "state":"gstin_state_mismatch",
                    "rounding":"line_mismatch"}[family]
            if family == "gst":
                tax = f"{base * 5 // 100}.00"
                total = str(base + base * 5 // 100)
                invoice_notes.append("GST Rate: 18%")
            if family == "words":
                invoice_notes.append("Amount in words: One rupee only")
            if family == "state":
                state = "24"
            if family == "rounding":
                price = f"{2 * case}.01"
                count = "2.5"
                net = total = f"{5 * case}.02"
                invoice_notes.append("Line rounding method: half-up")
            lines = [f"Line 17 - Widget {case} | {count} | {price} | {net}"]
            if family == "duplicate":
                lines.append(f"Line #017: Separate product {case} | 1 | {price} | {net}")
                net = total = str(base * 2)
            ident = f"REL-{family.upper()}-{case:02}"
            printed = ["INVOICE", "Vendor: Release QA Synthetic", f"Invoice Number: {ident}",
                       "Invoice Date: 2026-03-02", "Due Date: 2026-04-02", "Currency: INR",
                       f"GSTIN: {gstin(500+case,'27')}", f"Supplier State Code: {state}",
                       f"Subtotal: {net}", f"Tax Amount: {tax}", f"IGST: {tax}", f"Total: {total}",
                       *invoice_notes, "Description | Qty | Unit Price | Amount", *lines]
            path = fixtures / (ident+".pdf")
            if not path.exists():
                with pymupdf.open() as parsed:
                    parsed.new_page().insert_text((44,48), "\n".join(printed), fontsize=12)
                    parsed.save(path,no_new_id=True)
            state_ = run(path,"application/pdf",LocalProvider())
            fields = state_["fields"]
            original = fields.model_dump_json()
            issues = validate(fields,"IN").issues
            assert fields.model_dump_json() == original
            print(json.dumps({"id":ident,"fault":family,"found":any(issue.code==code for issue in issues),
                "codes":[issue.code for issue in issues]}),flush=True)


if __name__ == "__main__":
    {"clean": clean, "faults": faults}[sys.argv[2]]()
