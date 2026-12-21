from datetime import datetime, timedelta
from pathlib import Path
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import APIRouter, Depends, File, Header, Query, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ConfigDict

from app.documents import repository, service
from app.documents.models import Document, DocumentVersion
from app.documents.storage import LocalStorage, UploadError
from app.identity.api import Config, Db, require_permission
from app.identity.models import User
from app.identity.security import signing_key, utcnow
from app.validation.models import InvoiceRecord
from app.validation.risk import RiskLevel
from app.validation.service import active_invoices

router = APIRouter(prefix="/organizations/{organization_id}/documents", tags=["documents"])
Reader = Annotated[User, Depends(require_permission("documents:read"))]
Writer = Annotated[User, Depends(require_permission("documents:write"))]
Deleter = Annotated[User, Depends(require_permission("documents:delete"))]
Upload = Annotated[UploadFile, File()]


class DocumentView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    title: str
    status: str
    created_at: datetime
    risk_level: RiskLevel | None = None


class VersionView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    number: int
    original_name: str
    mime_type: str
    size: int
    created_at: datetime


class DocumentPage(BaseModel):
    items: list[DocumentView]
    total: int


@router.get("")
def list_documents(
    organization_id: UUID,
    db: Db,
    reader: Reader,
    q: Annotated[str, Query(max_length=120)] = "",
    status: Annotated[str, Query(max_length=32)] = "",
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentPage:
    docs, count = repository.list_documents(db, organization_id, q, status, limit, offset)
    risks = (
        dict(
            db.execute(
                active_invoices(organization_id)
                .with_only_columns(Document.id, InvoiceRecord.risk_level)
                .where(Document.id.in_([doc.id for doc in docs]))
            )
            .tuples()
            .all()
        )
        if docs
        else {}
    )
    items = [
        DocumentView.model_validate(doc).model_copy(update={"risk_level": risks.get(doc.id)})
        for doc in docs
    ]
    return DocumentPage(items=items, total=count)


@router.post("", status_code=201)
def upload(
    organization_id: UUID,
    db: Db,
    settings: Config,
    writer: Writer,
    file: Upload,
) -> DocumentView:
    return DocumentView.model_validate(
        service.upload(db, settings, organization_id, writer.id, file.filename or "", file.file)
    )


@router.get("/{document_id}")
def details(organization_id: UUID, document_id: UUID, db: Db, reader: Reader) -> DocumentView:
    return DocumentView.model_validate(service.get_document(db, organization_id, document_id))


@router.get("/{document_id}/versions")
def versions(
    organization_id: UUID,
    document_id: UUID,
    db: Db,
    reader: Reader,
) -> list[VersionView]:
    service.get_document(db, organization_id, document_id)
    return [
        VersionView.model_validate(row)
        for row in db.scalars(repository.versions(db, organization_id, document_id))
    ]


@router.post("/{document_id}/versions", status_code=201)
def upload_version(
    organization_id: UUID,
    document_id: UUID,
    db: Db,
    settings: Config,
    writer: Writer,
    file: Upload,
) -> DocumentView:
    return DocumentView.model_validate(
        service.upload(
            db,
            settings,
            organization_id,
            writer.id,
            file.filename or "",
            file.file,
            document_id,
        )
    )


@router.post("/{document_id}/versions/{number}/download-ticket")
def ticket(
    organization_id: UUID,
    document_id: UUID,
    number: int,
    db: Db,
    settings: Config,
    reader: Reader,
) -> dict[str, str]:
    service.get_document(db, organization_id, document_id)
    versions = repository.versions(db, organization_id, document_id)
    if db.scalar(versions.where(DocumentVersion.number == number)) is None:
        raise UploadError(404, "Document version not found")
    now = utcnow()
    claims = {
        "sub": str(reader.id),
        "aud": "documind-download",
        "iat": now,
        "exp": now + timedelta(seconds=60),
        "scope": f"{organization_id}/{document_id}/{number}",
    }
    return {"ticket": jwt.encode(claims, signing_key(settings), algorithm="HS256")}


@router.get("/{document_id}/versions/{number}/content", response_class=FileResponse)
def download(
    organization_id: UUID,
    document_id: UUID,
    number: int,
    db: Db,
    settings: Config,
    reader: Reader,
    download_ticket: Annotated[str, Header(alias="X-Download-Ticket")] = "",
    inline: bool = False,
) -> FileResponse:
    service.get_document(db, organization_id, document_id)
    try:
        claims = jwt.decode(
            download_ticket,
            signing_key(settings),
            algorithms=["HS256"],
            audience="documind-download",
            options={"require": ["sub", "iat", "exp", "scope"]},
        )
    except jwt.InvalidTokenError as exc:
        raise UploadError(403, "Invalid or expired download ticket") from exc
    if claims["scope"] != f"{organization_id}/{document_id}/{number}" or claims["sub"] != str(
        reader.id
    ):
        raise UploadError(403, "Download ticket does not authorize this version")
    statement = repository.versions(db, organization_id, document_id)

    version = db.scalar(statement.where(DocumentVersion.number == number))
    if version is None:
        raise UploadError(404, "Document version not found")
    path: Path = LocalStorage(settings.document_storage).path(version.storage_key)
    if not path.is_file():
        raise UploadError(404, "Document file not found")
    return FileResponse(
        path,
        media_type=version.mime_type,
        filename=version.original_name,
        content_disposition_type="inline" if inline else "attachment",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{document_id}", status_code=204)
def delete(organization_id: UUID, document_id: UUID, db: Db, deleter: Deleter) -> Response:
    service.delete_document(db, organization_id, document_id, deleter.id)
    return Response(status_code=204)
