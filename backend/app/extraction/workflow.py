import re
from pathlib import Path
from typing import Any, TypedDict, cast

import httpx
from langgraph.graph import END, START, StateGraph
from pydantic import ValidationError

from app.extraction.providers import (
    INVOICE_ID_LABEL,
    INVOICE_ID_SEPARATOR,
    GeminiFailure,
    LLMProvider,
    LocalProvider,
)
from app.extraction.schema import DocumentType, InvoiceFields
from app.extraction.text import OcrText, extract_text


class ExtractionState(TypedDict, total=False):
    path: Path
    mime: str
    pages: list[str]
    document_type: DocumentType
    fields: InvoiceFields
    provider: str
    notes: str | None


def read(state: ExtractionState) -> dict[str, object]:
    return {"pages": extract_text(state["path"], state["mime"])}


def classify(state: ExtractionState) -> dict[str, object]:
    first_page = state["pages"][0][:3000]
    headings = (
        ("purchase_order", r"purchase\s+order"),
        (
            "invoice",
            r"(?:(?:tax|commercial|sales|pro forma)\s+)?invoice"
            r"(?=\s*$|[ \t]+[/â€“-]|[ \t]+page\b)",
        ),
        ("receipt", r"(?:(?:payment|sales|purchase)\s+)?receipt"),
        ("contract", r"(?:service\s+)?(?:agreement|contract)"),
    )
    for kind, pattern in headings:
        if re.search(rf"(?im)^\s*{pattern}\b", first_page):
            return {"document_type": kind}
    has_invoice_id = re.search(
        rf"(?im)^[ \t]*(?:{INVOICE_ID_LABEL}){INVOICE_ID_SEPARATOR}\S", first_page
    )
    has_amount = re.search(r"(?im)^\s*(?:subtotal|tax amount|grand total)[ \t]*:", first_page)
    has_issue_date = re.search(
        r"(?im)^[ \t]*(?:invoice date|date of issue|issue date|issued on|billing date|date)"
        r"[ \t]*:[ \t]*\d",
        first_page,
    )
    if has_invoice_id and (has_issue_date or has_amount):
        return {"document_type": "invoice"}
    return {"document_type": "unclassified"}


def with_ocr_confidence(fields: InvoiceFields, pages: list[str]) -> InvoiceFields:
    if not any(isinstance(page, OcrText) for page in pages):
        return fields

    def cap(field: dict[str, Any] | None) -> None:
        if field is None:
            return
        evidence = field["evidence"]
        if evidence["page"] > len(pages):
            return
        page = pages[evidence["page"] - 1]
        if isinstance(page, OcrText):
            evidence["confidence"] = min(
                evidence["confidence"], page.confidence_for(evidence["snippet"])
            )

    values = fields.model_dump()
    for name, value in values.items():
        if name == "line_items":
            for line in value or []:
                for item in line.values():
                    cap(item)
        else:
            cap(value)
    return InvoiceFields.model_validate(values)


def run(path: Path, mime: str, provider: LLMProvider) -> ExtractionState:
    def fields(state: ExtractionState) -> dict[str, Any]:
        if state["document_type"] == "receipt":
            return {
                "fields": LocalProvider().extract(state["pages"]),
                "provider": "local",
                "notes": "manual_review",
            }
        if state["document_type"] == "unclassified":
            return {
                "fields": LocalProvider().extract(state["pages"]),
                "provider": "local",
                "notes": "unclassified_needs_human_review",
            }
        if state["document_type"] != "invoice":
            return {"fields": InvoiceFields(), "provider": "local", "notes": "manual_review"}
        try:
            result = provider.extract(state["pages"])
        except GeminiFailure as error:
            result = LocalProvider().extract(state["pages"])
            return {"fields": result, "provider": "local", "notes": str(error)}
        except (httpx.HTTPError, ValidationError, KeyError, ValueError, IndexError):
            result = LocalProvider().extract(state["pages"])
            return {"fields": result, "provider": "local", "notes": "provider_unavailable"}
        return {"fields": result, "provider": provider.name, "notes": None}

    workflow = StateGraph(ExtractionState)
    workflow.add_node("read", read)
    workflow.add_node("classify", classify)
    workflow.add_node("extract", fields)
    workflow.add_edge(START, "read")
    workflow.add_edge("read", "classify")
    workflow.add_edge("classify", "extract")
    workflow.add_edge("extract", END)
    result = cast(ExtractionState, workflow.compile().invoke({"path": path, "mime": mime}))
    result["fields"] = with_ocr_confidence(result["fields"], result["pages"])
    return result
