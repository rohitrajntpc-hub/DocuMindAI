from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document, DocumentVersion
from app.extraction.jobs import claim
from app.extraction.models import ProcessingJob
from app.identity.models import Organization, User


def test_simultaneous_workers_claim_once(database: Engine) -> None:
    with Session(database, expire_on_commit=False) as db:
        organization = Organization(name="Concurrent work")
        user = User(email="concurrent-worker@example.com", password_hash="test")
        db.add_all([organization, user])
        db.flush()
        document = Document(organization_id=organization.id, title="Concurrent", created_by=user.id)
        db.add(document)
        db.flush()
        version = DocumentVersion(
            organization_id=organization.id,
            document_id=document.id,
            number=1,
            original_name="invoice.pdf",
            mime_type="application/pdf",
            size=100,
            content_sha256="f" * 64,
            storage_key=uuid4().hex,
            created_by=user.id,
        )
        db.add(version)
        db.flush()
        job = ProcessingJob(organization_id=organization.id, document_version_id=version.id)
        db.add(job)
        db.commit()
        identity = job.id
        tenant = organization.id

    start = Barrier(2)

    def worker() -> bool:
        with Session(database) as db:
            start.wait(timeout=10)
            return claim(db, identity, tenant) is not None

    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(worker)
        second = executor.submit(worker)
        results = (first.result(timeout=15), second.result(timeout=15))
    assert sorted(results) == [False, True]
