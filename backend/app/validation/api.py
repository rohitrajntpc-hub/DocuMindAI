from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.documents import repository, service
from app.extraction.api import Reader
from app.identity.api import Db
from app.validation.models import DuplicateMatch, InvoiceRecord, ValidationIssue
from app.validation.service import active_invoices

router = APIRouter(prefix="/organizations/{organization_id}/documents", tags=["validation"])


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


@router.get("/{document_id}/findings")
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
