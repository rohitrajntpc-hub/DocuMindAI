from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy import func, select

from app.documents.models import Document, DocumentVersion
from app.extraction.models import ProcessingJob
from app.identity.api import Db, require_permission
from app.identity.models import AuditLog, User
from app.validation.models import DuplicateMatch, InvoiceRecord

router = APIRouter(prefix="/organizations/{organization_id}", tags=["metrics"])
Reader = Annotated[User, Depends(require_permission("organization:read"))]
Auditor = Annotated[User, Depends(require_permission("organization:settings"))]


class Trend(BaseModel):
    month: str
    uploaded: int
    approved: int


class Analytics(BaseModel):
    statuses: dict[str, int]
    total_uploaded: int
    processed: int
    duplicate_warnings: int
    total_by_currency: dict[str, Decimal]
    processing_seconds: float | None
    monthly: list[Trend]
    provider_fallbacks: dict[str, int]


class AuditEntry(BaseModel):
    actor_id: UUID
    target_id: UUID | None
    action: str
    created_at: datetime


@router.get("/analytics")
def analytics(organization_id: UUID, db: Db, reader: Reader) -> Analytics:
    doc_scope = (Document.organization_id == organization_id, Document.deleted_at.is_(None))
    counts = dict(
        db.execute(
            select(Document.status, func.count()).where(*doc_scope).group_by(Document.status)
        )
        .tuples()
        .all()
    )
    latest = (
        select(
            DocumentVersion.document_id,
            func.max(DocumentVersion.number).label("number"),
        )
        .where(DocumentVersion.organization_id == organization_id)
        .group_by(DocumentVersion.document_id)
        .subquery()
    )
    eligible = (
        DocumentVersion.organization_id == organization_id,
        DocumentVersion.number == latest.c.number,
    )
    invoices = (
        select(InvoiceRecord.id)
        .join(DocumentVersion, DocumentVersion.id == InvoiceRecord.document_version_id)
        .join(latest, latest.c.document_id == DocumentVersion.document_id)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(*doc_scope, *eligible, InvoiceRecord.organization_id == organization_id)
    )
    sums = dict(
        db.execute(
            select(InvoiceRecord.currency, func.sum(InvoiceRecord.total))
            .where(
                InvoiceRecord.id.in_(invoices),
                InvoiceRecord.total.is_not(None),
                InvoiceRecord.currency != "",
            )
            .group_by(InvoiceRecord.currency)
        )
        .tuples()
        .all()
    )
    duplicates = (
        db.scalar(
            select(func.count())
            .select_from(DuplicateMatch)
            .where(
                DuplicateMatch.organization_id == organization_id,
                DuplicateMatch.invoice_id.in_(invoices),
                DuplicateMatch.matched_invoice_id.in_(invoices),
            )
        )
        or 0
    )
    elapsed = db.scalar(
        select(
            func.avg(
                func.extract(
                    "epoch",
                    ProcessingJob.completed_at - ProcessingJob.started_at,
                )
            )
        ).where(
            ProcessingJob.organization_id == organization_id, ProcessingJob.status == "completed"
        )
    )
    current = datetime.now(UTC)
    first_index = current.year * 12 + current.month - 6
    months = [
        f"{(index - 1) // 12:04d}-{(index - 1) % 12 + 1:02d}"
        for index in range(first_index + 1, first_index + 7)
    ]
    cutoff = datetime.fromisoformat(months[0] + "-01").replace(tzinfo=UTC)
    upload_month = func.to_char(func.timezone("UTC", Document.created_at), "YYYY-MM")
    uploaded = dict(
        db.execute(
            select(upload_month, func.count())
            .where(
                *doc_scope,
                Document.created_at >= cutoff,
            )
            .group_by(upload_month)
        )
        .tuples()
        .all()
    )
    approval_month = func.to_char(func.timezone("UTC", AuditLog.created_at), "YYYY-MM")
    approved = dict(
        db.execute(
            select(approval_month, func.count())
            .where(
                AuditLog.organization_id == organization_id,
                AuditLog.action == "review.approved",
                AuditLog.created_at >= cutoff,
            )
            .group_by(approval_month)
        )
        .tuples()
        .all()
    )
    fallback_reason = ProcessingJob.provider_fallback_reason
    provider_fallbacks = dict(
        db.execute(
            select(fallback_reason, func.count())
            .join(DocumentVersion, DocumentVersion.id == ProcessingJob.document_version_id)
            .join(latest, latest.c.document_id == DocumentVersion.document_id)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(
                *doc_scope,
                *eligible,
                ProcessingJob.organization_id == organization_id,
                fallback_reason.is_not(None),
            )
            .group_by(fallback_reason)
        ).tuples().all()
    )
    return Analytics(
        statuses=counts,
        total_uploaded=sum(counts.values()),
        processed=sum(
            counts.get(status, 0)
            for status in ("needs_review", "confirmed", "approved", "rejected")
        ),
        duplicate_warnings=duplicates,
        provider_fallbacks={
            reason: count for reason, count in provider_fallbacks.items() if reason
        },
        total_by_currency={code: amount for code, amount in sums.items() if amount is not None},
        processing_seconds=float(elapsed) if elapsed is not None else None,
        monthly=[
            Trend(month=month, uploaded=uploaded.get(month, 0), approved=approved.get(month, 0))
            for month in months
        ],
    )


@router.get("/audit")
def entries(
    organization_id: UUID,
    db: Db,
    auditor: Auditor,
    action: Annotated[str | None, Query(max_length=64)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[AuditEntry]:
    statement = select(AuditLog).where(AuditLog.organization_id == organization_id)
    if action:
        statement = statement.where(AuditLog.action == action)
    rows = db.scalars(
        statement.order_by(AuditLog.created_at.desc(), AuditLog.id).limit(limit).offset(offset)
    )
    return [
        AuditEntry(
            actor_id=row.actor_id,
            target_id=row.target_id,
            action=row.action,
            created_at=row.created_at,
        )
        for row in rows
    ]
