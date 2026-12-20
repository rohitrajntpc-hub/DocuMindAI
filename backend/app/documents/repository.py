from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.documents.models import Document, DocumentVersion


def active(organization_id: UUID) -> Select[tuple[Document]]:
    return select(Document).where(
        Document.organization_id == organization_id,
        Document.deleted_at.is_(None),
    )


def get_document(
    db: Session,
    organization_id: UUID,
    document_id: UUID,
    *,
    lock: bool = False,
) -> Document | None:
    statement = active(organization_id).where(Document.id == document_id)
    return db.scalar(statement.with_for_update() if lock else statement)


def list_documents(
    db: Session,
    organization_id: UUID,
    query: str,
    status: str,
    limit: int,
    offset: int,
) -> tuple[list[Document], int]:
    statement = active(organization_id)
    if query:
        statement = statement.where(Document.title.icontains(query, autoescape=True))
    if status:
        statement = statement.where(Document.status == status)
    count = db.scalar(select(func.count()).select_from(statement.subquery())) or 0
    records = db.scalars(
        statement.order_by(Document.created_at.desc(), Document.id).limit(limit).offset(offset)
    )
    return list(records), count


def versions(
    db: Session,
    organization_id: UUID,
    document_id: UUID,
) -> Select[tuple[DocumentVersion]]:
    return (
        select(DocumentVersion)
        .where(
            DocumentVersion.organization_id == organization_id,
            DocumentVersion.document_id == document_id,
        )
        .order_by(DocumentVersion.number.desc())
    )
