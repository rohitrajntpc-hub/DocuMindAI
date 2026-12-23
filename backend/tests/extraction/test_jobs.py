from pathlib import Path
from uuid import uuid4

import pymupdf
import pytest
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document, DocumentVersion
from app.extraction import tasks
from app.extraction.jobs import claim, enqueue, finish
from app.extraction.models import ExtractionResult, ProcessingJob
from app.extraction.providers import LocalProvider
from app.extraction.workflow import run
from app.identity.models import Organization, User


def test_job_claim_is_exclusive_and_completion_is_idempotent(
    database: Engine, tmp_path: Path
) -> None:
    path = tmp_path / "invoice.pdf"
    with pymupdf.open() as pdf:
        pdf.new_page().insert_text((40, 40), "INVOICE\nVendor: Example Supplies\nTotal: 118.00")
        pdf.save(path)
    with Session(database, expire_on_commit=False) as db:
        org = Organization(name="Queue tests")
        user = User(email="queue@example.com", password_hash="test")
        db.add_all([org, user])
        db.flush()
        document = Document(organization_id=org.id, title="Invoice", created_by=user.id)
        db.add(document)
        db.flush()
        version = DocumentVersion(
            organization_id=org.id,
            document_id=document.id,
            number=1,
            original_name="invoice.pdf",
            mime_type="application/pdf",
            content_sha256="0" * 64,
            size=path.stat().st_size,
            storage_key=uuid4().hex,
            created_by=user.id,
        )
        db.add(version)
        db.flush()
        enqueue(db, document, version)
        db.commit()
        job_id = db.scalar(select(ProcessingJob.id))
        assert job_id is not None
        assert claim(db, job_id, uuid4()) is None
        taken = claim(db, job_id, org.id)
        assert taken is not None
        job, _ = taken
        lease = job.lease_id
        assert lease is not None
        assert claim(db, job_id, org.id) is None
        result = run(path, "application/pdf", LocalProvider())
        result["notes"] = "provider_rate_limit"
        finish(db, job_id, org.id, uuid4(), state=result)
        assert db.scalar(select(ExtractionResult)) is None
        finish(db, job_id, org.id, lease, state=result)
        finish(db, job_id, org.id, lease, state=result)
        assert len(list(db.scalars(select(ExtractionResult)))) == 1
        assert db.get_one(Document, document.id).status == "needs_review"
        assert db.get_one(ProcessingJob, job_id).provider_fallback_reason == "provider_rate_limit"


def test_invalid_storage_key_fails_job_without_leaving_a_lease(
    database: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = Organization(name="Invalid storage key")
        user = User(email="invalid-storage@example.com", password_hash="test")
        db.add_all([org, user])
        db.flush()
        document = Document(organization_id=org.id, title="Invoice", created_by=user.id)
        db.add(document)
        db.flush()
        version = DocumentVersion(
            organization_id=org.id,
            document_id=document.id,
            number=1,
            original_name="invoice.pdf",
            mime_type="application/pdf",
            content_sha256="0" * 64,
            size=1,
            storage_key="invalid-key",
            created_by=user.id,
        )
        db.add(version)
        db.flush()
        enqueue(db, document, version)
        db.commit()
        job_id = db.scalar(select(ProcessingJob.id))
        assert job_id is not None

    monkeypatch.setattr(tasks, "engine", lambda: database)
    tasks.process(str(job_id), str(org.id))

    with Session(database) as db:
        job = db.get_one(ProcessingJob, job_id)
        assert job.status == "failed"
        assert job.error_code == "invalid_storage_key"
        assert job.lease_id is None
        assert job.completed_at is not None
        assert db.get_one(Document, document.id).status == "failed"
