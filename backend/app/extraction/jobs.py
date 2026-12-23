from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session

from app.documents.models import Document, DocumentVersion
from app.extraction.models import ExtractedField, ExtractionResult, ProcessingJob

if TYPE_CHECKING:
    from app.extraction.workflow import ExtractionState
from app.identity.security import utcnow
from app.validation.service import validate_version

LEASE_SECONDS = 160
MAX_ATTEMPTS = 3


def enqueue(db: Session, doc: Document, version: DocumentVersion) -> None:
    doc.status = "queued"
    db.add(ProcessingJob(organization_id=doc.organization_id, document_version_id=version.id))


def available() -> ColumnElement[bool]:
    now = utcnow()
    stale = now - timedelta(seconds=LEASE_SECONDS)
    return or_(
        and_(ProcessingJob.status == "queued", ProcessingJob.available_at <= now),
        and_(ProcessingJob.status == "running", ProcessingJob.started_at <= stale),
    )


def current_document(
    db: Session,
    version: DocumentVersion,
    *,
    lock: bool = False,
) -> Document | None:
    statement = select(Document).where(
        Document.id == version.document_id,
        Document.organization_id == version.organization_id,
        Document.deleted_at.is_(None),
    )
    document = db.scalar(statement.with_for_update() if lock else statement)
    latest = db.scalar(
        select(func.max(DocumentVersion.number)).where(
            DocumentVersion.document_id == version.document_id,
            DocumentVersion.organization_id == version.organization_id,
        )
    )
    return document if latest == version.number else None


def claim(
    db: Session, job_id: UUID, organization_id: UUID
) -> tuple[ProcessingJob, DocumentVersion] | None:
    job = db.scalar(
        select(ProcessingJob)
        .where(
            ProcessingJob.id == job_id,
            ProcessingJob.organization_id == organization_id,
            available(),
        )
        .with_for_update()
    )
    if job is None:
        return None
    version = db.scalar(
        select(DocumentVersion).where(
            DocumentVersion.id == job.document_version_id,
            DocumentVersion.organization_id == job.organization_id,
        )
    )
    document = current_document(db, version, lock=True) if version else None
    if version is None or document is None:
        job.status = "cancelled"
        db.commit()
        return None
    if job.attempts >= MAX_ATTEMPTS:
        job.status = "failed"
        job.error_code = "attempts_exhausted"
        job.completed_at = utcnow()
        document.status = "failed"
        db.commit()
        return None
    job.status = "running"
    job.attempts += 1
    job.started_at = utcnow()
    job.lease_id = uuid4()
    document.status = "processing"
    db.commit()
    return job, version


def finish(
    db: Session,
    job_id: UUID,
    organization_id: UUID,
    lease_id: UUID,
    state: ExtractionState | None = None,
    error: str | None = None,
    *,
    retry: bool = False,
) -> None:
    job = db.scalar(
        select(ProcessingJob)
        .where(
            ProcessingJob.id == job_id,
            ProcessingJob.organization_id == organization_id,
            ProcessingJob.lease_id == lease_id,
            ProcessingJob.status == "running",
        )
        .with_for_update()
    )
    if job is None:
        return
    version = db.scalar(
        select(DocumentVersion).where(
            DocumentVersion.id == job.document_version_id,
            DocumentVersion.organization_id == organization_id,
        )
    )
    document = current_document(db, version, lock=True) if version else None
    if document is None:
        job.status = "cancelled"
    elif state is not None and version is not None:
        db.add(
            ExtractionResult(
                organization_id=organization_id,
                document_version_id=job.document_version_id,
                document_type=state["document_type"],
                provider=state["provider"],
                fields=state["fields"].model_dump(mode="json"),
                notes=state.get("notes"),
            )
        )
        db.flush()
        if state["document_type"] in {"invoice", "unclassified"}:
            validate_version(db, organization_id, version, state["fields"])
        db.add_all(
            ExtractedField(
                organization_id=organization_id,
                document_version_id=version.id,
                field_name=name,
                value=field["value"],
                evidence=field["evidence"],
            )
            for name, field in state["fields"].model_dump(mode="json").items()
            if name != "line_items" and field is not None
        )
        reason = state.get("notes")
        if state["provider"] == "local" and reason and reason.startswith("provider_"):
            job.provider_fallback_reason = reason
        job.status = "completed"
        document.status = "needs_review"
    elif retry and job.attempts < MAX_ATTEMPTS:
        job.available_at = utcnow() + timedelta(seconds=2**job.attempts * 10)
        job.status = "queued"
        document.status = "queued"
    else:
        job.status = "failed"
        document.status = "failed"
    job.error_code = error
    job.lease_id = None
    if job.status != "queued":
        job.completed_at = utcnow()
    db.commit()
