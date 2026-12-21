from pathlib import PurePosixPath
from typing import BinaryIO
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.documents import repository
from app.documents.models import Document, DocumentVersion
from app.documents.storage import ClamScanner, LocalStorage, UploadError
from app.extraction.jobs import enqueue
from app.identity.security import utcnow
from app.identity.service import audit
from app.settings import Settings


def get_document(
    db: Session,
    organization_id: UUID,
    document_id: UUID,
    *,
    lock: bool = False,
) -> Document:
    document = repository.get_document(db, organization_id, document_id, lock=lock)
    if document is None:
        raise UploadError(404, "Document not found")
    return document


def upload(
    db: Session,
    config: Settings,
    organization_id: UUID,
    actor: UUID,
    name: str,
    stream: BinaryIO,
    document_id: UUID | None = None,
) -> Document:
    filename = PurePosixPath(name.replace("\\", "/")).name
    filename = "".join(character for character in filename if character.isprintable()).strip()[:255]
    filename = filename or "document"
    store = LocalStorage(config.document_storage)
    scanner = ClamScanner(config.clamav_host, config.clamav_port) if config.clamav_host else None
    existing = get_document(db, organization_id, document_id, lock=True) if document_id else None
    blob = store.put(stream, config.document_max_bytes, scanner)
    try:
        doc = existing or Document(
            organization_id=organization_id, title=filename, created_by=actor
        )
        db.add(doc)
        db.flush()
        previous = db.scalar(repository.versions(db, organization_id, doc.id).limit(1))
        version = DocumentVersion(
            organization_id=organization_id,
            document_id=doc.id,
            number=previous.number + 1 if previous else 1,
            original_name=filename,
            mime_type=blob.mime_type,
            content_sha256=blob.digest,
            size=blob.size,
            storage_key=blob.key,
            created_by=actor,
        )
        db.add(version)
        db.flush()
        enqueue(db, doc, version)
        audit(
            db,
            actor,
            "document.version_uploaded" if existing else "document.uploaded",
            organization_id,
            doc.id,
        )
        db.flush()
    except BaseException:
        store.remove(blob.key)
        raise
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        store.remove(blob.key)
        raise
    return doc


def delete_document(db: Session, organization_id: UUID, document_id: UUID, actor: UUID) -> None:
    doc = get_document(db, organization_id, document_id, lock=True)
    doc.deleted_at = utcnow()
    audit(db, actor, "document.deleted", organization_id, document_id)
    db.commit()
