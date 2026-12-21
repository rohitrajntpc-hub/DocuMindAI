from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.documents import repository
from app.documents.models import Document, DocumentVersion
from app.documents.service import get_document
from app.documents.storage import UploadError
from app.extraction.jobs import enqueue
from app.extraction.models import ExtractionResult
from app.extraction.schema import Evidence, InvoiceFields
from app.identity.models import Organization
from app.identity.repository import membership_for
from app.identity.security import utcnow
from app.identity.service import audit
from app.reporting.notifications import notify
from app.review.models import ApprovalAction, ApprovalWorkflow
from app.validation.models import InvoiceRecord
from app.validation.service import validate_version

Decision = Literal["confirmed", "approved", "rejected"]
EDITABLE = tuple(name for name in InvoiceFields.model_fields if name != "line_items")


class ActionView(BaseModel):
    actor_id: UUID
    action: str
    message: str | None
    created_at: datetime


class ReviewView(BaseModel):
    status: str
    fields: InvoiceFields
    history: list[ActionView]
    requires_accountant_submission: bool = False
    requires_finance_approval: bool = False


def current(
    db: Session,
    organization_id: UUID,
    document_id: UUID,
    *,
    lock: bool = False,
) -> tuple[Document, DocumentVersion, ApprovalWorkflow | None]:
    doc = get_document(db, organization_id, document_id, lock=lock)
    version = db.scalar(repository.versions(db, organization_id, document_id).limit(1))
    if version is None:
        raise UploadError(404, "Version not found")
    row = db.scalar(
        select(ApprovalWorkflow).where(
            ApprovalWorkflow.organization_id == organization_id,
            ApprovalWorkflow.document_version_id == version.id,
        )
    )
    return doc, version, row


def source_fields(
    db: Session,
    version: DocumentVersion,
    workflow: ApprovalWorkflow | None,
) -> InvoiceFields:
    if workflow is not None and workflow.edited_fields is not None:
        return InvoiceFields.model_validate(workflow.edited_fields)
    source = db.scalar(
        select(ExtractionResult).where(
            ExtractionResult.document_version_id == version.id,
            ExtractionResult.organization_id == version.organization_id,
        )
    )
    return InvoiceFields.model_validate(source.fields) if source else InvoiceFields()


def approval_route(
    db: Session, version: DocumentVersion, *, lock: bool = False
) -> Literal["accountant", "finance_manager"] | None:
    organization = db.get_one(Organization, version.organization_id, with_for_update=lock)
    threshold = organization.approval_threshold
    if threshold is None:
        return None
    invoice = db.scalar(
        select(InvoiceRecord).where(
            InvoiceRecord.organization_id == version.organization_id,
            InvoiceRecord.document_version_id == version.id,
        )
    )
    if invoice is None:
        return None
    if (
        invoice.total is None
        or invoice.total < 0
        or invoice.currency != organization.approval_currency
        or invoice.total > threshold
    ):
        return "finance_manager"
    return "accountant"


def view(db: Session, organization_id: UUID, document_id: UUID) -> ReviewView:
    doc, version, workflow = current(db, organization_id, document_id)
    history = []
    if workflow:
        actions = db.scalars(
            select(ApprovalAction)
            .where(
                ApprovalAction.workflow_id == workflow.id,
                ApprovalAction.organization_id == organization_id,
            )
            .order_by(ApprovalAction.created_at, ApprovalAction.id)
        )
        history = [
            ActionView(
                actor_id=item.actor_id,
                action=item.action,
                message=item.message,
                created_at=item.created_at,
            )
            for item in actions
        ]
    route = approval_route(db, version)
    return ReviewView(
        status=doc.status,
        fields=source_fields(db, version, workflow),
        history=history,
        requires_accountant_submission=route == "accountant",
        requires_finance_approval=route == "finance_manager"
        or bool(workflow and workflow.finance_approval_required),
    )


def workflow_for(
    db: Session,
    organization_id: UUID,
    version: DocumentVersion,
    workflow: ApprovalWorkflow | None,
) -> ApprovalWorkflow:
    if workflow is None:
        workflow = ApprovalWorkflow(organization_id=organization_id, document_version_id=version.id)
        db.add(workflow)
        db.flush()
    return workflow


def record(
    db: Session,
    doc: Document,
    workflow: ApprovalWorkflow,
    actor_id: UUID,
    action: str,
    message: str | None = None,
    change: dict[str, Any] | None = None,
) -> None:
    workflow.updated_at = utcnow()
    db.add(
        ApprovalAction(
            organization_id=doc.organization_id,
            workflow_id=workflow.id,
            actor_id=actor_id,
            action=action,
            message=message,
            change=change,
        )
    )
    audit(db, actor_id, f"review.{action}", doc.organization_id, doc.id)


def edit(
    db: Session,
    organization_id: UUID,
    document_id: UUID,
    actor_id: UUID,
    values: dict[str, str | None],
) -> ReviewView:
    doc, version, existing = current(db, organization_id, document_id, lock=True)
    if doc.status not in {"needs_review", "confirmed"}:
        raise UploadError(409, "Only documents awaiting review can be edited")
    workflow = workflow_for(db, organization_id, version, existing)
    before = source_fields(db, version, workflow).model_dump(mode="json")
    after = dict(before)
    changes = {}
    for key, value in values.items():
        if key not in EDITABLE:
            raise UploadError(422, "Unknown or unsupported review field")
        if value == (before[key]["value"] if before[key] else None):
            continue
        evidence = Evidence(page=1, snippet="Entered by a reviewer", confidence=1)
        after[key] = {"value": value, "evidence": evidence.model_dump()} if value else None
        changes[key] = {"old": before[key], "new": after[key]}
    if changes:
        fields = InvoiceFields.model_validate(after)
        workflow.edited_fields = fields.model_dump(mode="json")
        workflow.status = "pending"
        workflow.finance_approval_required = False
        doc.status = "needs_review"
        validate_version(db, organization_id, version, fields)
        record(db, doc, workflow, actor_id, "edited", change=changes)
        db.commit()
    return view(db, organization_id, document_id)


def decide(
    db: Session,
    organization_id: UUID,
    document_id: UUID,
    actor_id: UUID,
    decision: Decision,
    message: str | None,
) -> ReviewView:
    doc, version, existing = current(db, organization_id, document_id, lock=True)
    if doc.status not in {"needs_review", "confirmed", "failed"}:
        raise UploadError(409, "The document cannot be decided in its current state")
    if decision == "approved" and doc.status != "confirmed":
        raise UploadError(409, "Confirm the review before approving")
    if decision == "confirmed" and doc.status != "needs_review":
        raise UploadError(409, "Only documents awaiting review can be confirmed")
    if decision == "rejected" and not message:
        raise UploadError(422, "A rejection reason is required")
    workflow = workflow_for(db, organization_id, version, existing)
    route = approval_route(db, version, lock=True) if decision != "rejected" else None
    change = None
    if decision == "confirmed":
        if route == "accountant":
            membership = membership_for(db, organization_id, actor_id)
            if membership is None or membership.role_name != "accountant":
                raise UploadError(403, "An Accountant must submit this invoice")
        workflow.finance_approval_required = route == "finance_manager"
        change = {"approval_route": route or "standard"}
    elif decision == "approved" and (
        workflow.finance_approval_required or route == "finance_manager"
    ):
        membership = membership_for(db, organization_id, actor_id)
        if membership is None or membership.role_name != "finance_manager":
            raise UploadError(403, "A Finance Manager must approve this invoice")
        change = {"approval_route": "finance_manager"}
    workflow.status = decision
    doc.status = decision
    record(db, doc, workflow, actor_id, decision, message, change=change)
    if decision in {"approved", "rejected"}:
        notify(db, doc, decision)
    db.commit()
    return view(db, organization_id, document_id)


def comment(
    db: Session,
    organization_id: UUID,
    document_id: UUID,
    actor_id: UUID,
    message: str,
) -> ReviewView:
    doc, version, existing = current(db, organization_id, document_id, lock=True)
    workflow = workflow_for(db, organization_id, version, existing)
    record(db, doc, workflow, actor_id, "commented", message)
    db.commit()
    return view(db, organization_id, document_id)


def reprocess(
    db: Session,
    organization_id: UUID,
    document_id: UUID,
    actor_id: UUID,
) -> ReviewView:
    doc, previous, existing = current(db, organization_id, document_id, lock=True)
    if doc.status in {"queued", "processing", "approved"}:
        raise UploadError(409, "Document cannot be reprocessed in its current state")
    workflow = workflow_for(db, organization_id, previous, existing)
    record(db, doc, workflow, actor_id, "reprocessed")
    version = DocumentVersion(
        organization_id=organization_id,
        document_id=document_id,
        number=previous.number + 1,
        original_name=previous.original_name,
        mime_type=previous.mime_type,
        content_sha256=previous.content_sha256,
        size=previous.size,
        storage_key=previous.storage_key,
        created_by=actor_id,
    )
    db.add(version)
    db.flush()
    enqueue(db, doc, version)
    db.commit()
    return view(db, organization_id, document_id)
