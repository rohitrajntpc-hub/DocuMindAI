from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select

from app.documents import repository, service
from app.extraction.models import ExtractedField, ExtractionResult, ProcessingJob
from app.extraction.schema import InvoiceFields
from app.identity.api import Db, require_permission
from app.identity.models import Organization, User
from app.identity.service import audit

router = APIRouter(prefix="/organizations/{organization_id}", tags=["extraction"])
Reader = Annotated[User, Depends(require_permission("documents:read"))]
Admin = Annotated[User, Depends(require_permission("organization:settings"))]


class ExtractionView(BaseModel):
    status: str
    attempts: int = 0
    provider: str | None = None
    document_type: str | None = None
    fields: InvoiceFields | None = None
    outcome: str | None = None


class DataPolicy(BaseModel):
    external_ai_enabled: bool


@router.get("/documents/{document_id}/extraction")
def extraction(
    organization_id: UUID,
    document_id: UUID,
    db: Db,
    reader: Reader,
) -> ExtractionView:
    document = service.get_document(db, organization_id, document_id)
    version = db.scalar(repository.versions(db, organization_id, document_id).limit(1))
    if version is None:
        return ExtractionView(status=document.status)
    job = db.scalar(
        select(ProcessingJob).where(
            ProcessingJob.organization_id == organization_id,
            ProcessingJob.document_version_id == version.id,
        )
    )
    result = db.scalar(
        select(ExtractionResult).where(
            ExtractionResult.organization_id == organization_id,
            ExtractionResult.document_version_id == version.id,
        )
    )
    fields = None
    if result is not None:
        data = dict(result.fields)
        rows = db.scalars(
            select(ExtractedField).where(
                ExtractedField.organization_id == organization_id,
                ExtractedField.document_version_id == version.id,
            )
        )
        for row in rows:
            data[row.field_name] = {"value": row.value, "evidence": row.evidence}
        fields = InvoiceFields.model_validate(data)
    return ExtractionView(
        status=document.status,
        attempts=job.attempts if job else 0,
        provider=result.provider if result else None,
        document_type=result.document_type if result else None,
        fields=fields,
        outcome=result.notes if result else job.error_code if job else None,
    )


@router.get("/data-policy")
def policy(organization_id: UUID, db: Db, admin: Admin) -> DataPolicy:
    return DataPolicy(
        external_ai_enabled=db.get_one(Organization, organization_id).external_ai_enabled
    )


@router.put("/data-policy")
def update_policy(organization_id: UUID, body: DataPolicy, db: Db, admin: Admin) -> DataPolicy:
    organization = db.get_one(Organization, organization_id, with_for_update=True)
    organization.external_ai_enabled = body.external_ai_enabled
    action = (
        "organization.external_ai_enabled"
        if body.external_ai_enabled
        else "organization.external_ai_disabled"
    )
    audit(db, admin.id, action, organization_id)
    db.commit()
    return body
