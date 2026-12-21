from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from app.documents import repository, service
from app.documents.models import Document, DocumentVersion
from app.documents.storage import UploadError
from app.extraction.api import Reader
from app.extraction.models import ExtractionResult
from app.extraction.schema import LineItem
from app.identity.api import Db
from app.review.models import ApprovalWorkflow
from app.validation.models import DuplicateMatch, InvoiceLineItem, InvoiceRecord, ValidationIssue
from app.validation.risk import RiskAssessment
from app.validation.service import active_invoices

router = APIRouter(prefix="/organizations/{organization_id}", tags=["validation"])


class IssueView(BaseModel):
    code: str
    field: str
    reason: str
    severity: str


class DuplicateView(BaseModel):
    matched_invoice_id: UUID
    reason: str
    confidence: Decimal


class Findings(BaseModel):
    issues: list[IssueView]
    duplicates: list[DuplicateView]
    risk: RiskAssessment | None = None


@router.get("/documents/{document_id}/findings")
def findings(organization_id: UUID, document_id: UUID, db: Db, reader: Reader) -> Findings:
    service.get_document(db, organization_id, document_id)
    version = db.scalar(repository.versions(db, organization_id, document_id).limit(1))
    invoice = (
        db.scalar(
            select(InvoiceRecord).where(
                InvoiceRecord.organization_id == organization_id,
                InvoiceRecord.document_version_id == version.id,
            )
        )
        if version
        else None
    )
    if invoice is None:
        return Findings(issues=[], duplicates=[])
    issues = db.scalars(
        select(ValidationIssue).where(
            ValidationIssue.organization_id == organization_id,
            ValidationIssue.invoice_id == invoice.id,
        )
    )
    duplicates = db.scalars(
        select(DuplicateMatch).where(
            DuplicateMatch.organization_id == organization_id,
            DuplicateMatch.invoice_id == invoice.id,
            DuplicateMatch.matched_invoice_id.in_(
                active_invoices(organization_id).with_only_columns(InvoiceRecord.id)
            ),
        )
    )
    return Findings(
        risk=(
            RiskAssessment(level=invoice.risk_level, reasons=invoice.risk_reasons or [])
            if invoice.risk_level
            else None
        ),
        issues=[
            IssueView(code=i.code, field=i.field, reason=i.reason, severity=i.severity)
            for i in issues
        ],
        duplicates=[
            DuplicateView(
                matched_invoice_id=d.matched_invoice_id, reason=d.reason, confidence=d.confidence
            )
            for d in duplicates
        ],
    )


class InvoiceSummary(BaseModel):
    document_id: UUID
    title: str
    status: str
    number: str | None
    vendor: str | None
    invoice_date: date | None
    total: Decimal | None
    currency: str


class InvoicePage(BaseModel):
    items: list[InvoiceSummary]
    has_more: bool


@router.get("/invoices")
def invoice_register(
    organization_id: UUID,
    db: Db,
    reader: Reader,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvoicePage:
    fields = func.coalesce(ApprovalWorkflow.edited_fields, ExtractionResult.fields)
    query = (
        active_invoices(organization_id)
        .with_only_columns(
            Document.id.label("document_id"),
            Document.title,
            Document.status,
            fields["invoice_number"]["value"].as_string().label("number"),
            fields["vendor_name"]["value"].as_string().label("vendor"),
            InvoiceRecord.invoice_date,
            InvoiceRecord.total,
            InvoiceRecord.currency,
        )
        .outerjoin(
            ExtractionResult,
            (ExtractionResult.document_version_id == DocumentVersion.id)
            & (ExtractionResult.organization_id == organization_id),
        )
        .outerjoin(
            ApprovalWorkflow,
            (ApprovalWorkflow.document_version_id == DocumentVersion.id)
            & (ApprovalWorkflow.organization_id == organization_id),
        )
        .order_by(InvoiceRecord.invoice_date.desc().nulls_last(), InvoiceRecord.id)
        .limit(limit + 1)
        .offset(offset)
    )
    rows = db.execute(query).mappings().all()
    return InvoicePage(
        items=[InvoiceSummary.model_validate(row) for row in rows[:limit]],
        has_more=len(rows) > limit,
    )


class InvoiceLineView(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    position: int
    description: str | None
    quantity: Decimal | None
    unit_price: Decimal | None
    line_total: Decimal | None
    source: LineItem


@router.get("/invoices/{document_id}/lines")
def invoice_lines(
    organization_id: UUID, document_id: UUID, db: Db, reader: Reader
) -> list[InvoiceLineView]:
    invoice = db.scalar(active_invoices(organization_id).where(Document.id == document_id))
    if invoice is None:
        raise UploadError(404, "Invoice not found")
    rows = db.scalars(
        select(InvoiceLineItem)
        .where(
            InvoiceLineItem.organization_id == organization_id,
            InvoiceLineItem.invoice_id == invoice.id,
        )
        .order_by(InvoiceLineItem.position)
    )
    return [InvoiceLineView.model_validate(row) for row in rows]
