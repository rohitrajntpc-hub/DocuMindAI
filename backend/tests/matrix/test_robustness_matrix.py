import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from io import BytesIO
from threading import Barrier

import pytest
from fastapi.testclient import TestClient
from matrix_support import identity, seed_org
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.documents import repository, service
from app.documents.models import Document, DocumentVersion
from app.documents.storage import LocalStorage
from app.extraction import tasks
from app.extraction.jobs import LEASE_SECONDS, claim, finish
from app.extraction.models import ProcessingJob
from app.identity.models import AuditLog
from app.identity.security import utcnow
from app.logging import JsonFormatter
from app.main import app
from scripts.seed_demo import invoice_pdf

pytestmark = [pytest.mark.robustness_matrix, pytest.mark.edge, pytest.mark.pipeline]


@pytest.fixture
def workspace(database, settings, tmp_path):
    settings.document_storage = tmp_path / "private"
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        actor, headers = identity(db, org, settings)
        db.commit()
    return org.id, actor.id, headers


def test_robustness_deferred_commit_rejection_leaves_no_orphan_blob(database, settings, workspace):
    org, actor, _ = workspace
    payload = invoice_pdf(7)
    with database.begin() as connection:
        connection.execute(
            text(
                "ALTER TABLE documents ADD CONSTRAINT fixture_unique_title UNIQUE (title) "
                "DEFERRABLE INITIALLY DEFERRED"
            )
        )
    with Session(database) as db:
        service.upload(db, settings, org, actor, "same.pdf", BytesIO(payload))
        stored = set(settings.document_storage.iterdir())
        with pytest.raises(IntegrityError):
            service.upload(db, settings, org, actor, "same.pdf", BytesIO(payload))
        db.rollback()
        assert db.scalar(select(func.count(Document.id))) == 1
    assert set(settings.document_storage.iterdir()) == stored


def test_robustness_scanner_io_failure_removes_written_bytes(tmp_path):
    class FailedScanner:
        def check(self, path):
            assert path.read_bytes().startswith(b"%PDF")
            raise OSError("injected scanner failure")

    with pytest.raises(OSError, match="injected scanner"):
        LocalStorage(tmp_path).put(BytesIO(invoice_pdf(8)), 1_000_000, FailedScanner())
    assert list(tmp_path.iterdir()) == []


def test_robustness_enqueue_failure_rolls_back_document_and_blob(
    database, settings, workspace, monkeypatch
):
    org, actor, _ = workspace

    def fail(*args):
        raise RuntimeError("synthetic queue failure")

    monkeypatch.setattr(service, "enqueue", fail)
    with Session(database) as db:
        with pytest.raises(RuntimeError, match="synthetic queue"):
            service.upload(db, settings, org, actor, "enqueue.pdf", BytesIO(invoice_pdf(9)))
        db.rollback()
        assert db.scalar(select(func.count(Document.id))) == 0
        assert db.scalar(select(func.count(DocumentVersion.id))) == 0
    assert list(settings.document_storage.iterdir()) == []


def test_robustness_parallel_version_uploads_keep_distinct_version_order(
    database, settings, workspace
):
    org, actor, _ = workspace
    with Session(database) as db:
        original = service.upload(
            db, settings, org, actor, "initial.pdf", BytesIO(invoice_pdf(10))
        ).id
    barrier = Barrier(2, timeout=20)

    def add(number):
        with Session(database) as db:
            barrier.wait()
            service.upload(
                db,
                settings,
                org,
                actor,
                f"version-{number}.pdf",
                BytesIO(invoice_pdf(number)),
                original,
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(add, number) for number in (11, 12)]
        for future in futures:
            future.result(timeout=30)
    with Session(database) as db:
        rows = list(db.scalars(select(DocumentVersion).order_by(DocumentVersion.number)))
        assert [row.number for row in rows] == [1, 2, 3]
        assert len({row.storage_key for row in rows}) == 3


def test_robustness_expired_worker_cannot_finish_another_workers_lease(
    database, settings, workspace
):
    org, actor, _ = workspace
    with Session(database, expire_on_commit=False) as db:
        service.upload(db, settings, org, actor, "lease.pdf", BytesIO(invoice_pdf(13)))
        original = db.scalar(select(ProcessingJob))
        first = claim(db, original.id, org)
        previous_lease = first[0].lease_id
        original.started_at = utcnow() - timedelta(seconds=LEASE_SECONDS + 3)
        db.commit()
        second = claim(db, original.id, org)
        latest = second[0].lease_id
        assert previous_lease != latest and second[0].attempts == 2
        finish(db, original.id, org, previous_lease, error="stale-worker")
        db.refresh(original)
        assert original.lease_id == latest and original.status == "running"


def test_robustness_worker_logs_generic_message_on_sensitive_exception(
    database,
    settings,
    workspace,
    monkeypatch,
    caplog,
):
    org, actor, _ = workspace
    with Session(database, expire_on_commit=False) as db:
        service.upload(db, settings, org, actor, "invoice.pdf", BytesIO(invoice_pdf(14)))
        job = db.scalar(select(ProcessingJob))

    def fail(*args):
        raise RuntimeError("synthetic-sensitive-amount-9087")

    monkeypatch.setattr(tasks, "engine", lambda: database)
    monkeypatch.setattr(tasks, "Settings", lambda: settings)
    monkeypatch.setattr(tasks, "run", fail)
    tasks.process(str(job.id), str(org))
    assert "Unexpected extraction failure" in caplog.text
    assert "synthetic-sensitive-amount-9087" not in caplog.text
    record = next(row for row in caplog.records if "Unexpected extraction failure" in row.message)
    assert json.loads(JsonFormatter().format(record))["logger"] == "app.extraction.tasks"


def test_robustness_api_unexpected_failure_does_not_reflect_internal_exception(
    client, workspace, monkeypatch
):
    org, _, headers = workspace

    def fail(*args):
        raise RuntimeError("synthetic database detail")

    monkeypatch.setattr(repository, "list_documents", fail)
    with TestClient(app, raise_server_exceptions=False) as safe:
        response = safe.get(f"/organizations/{org}/documents", headers=headers)
    assert response.status_code == 500
    assert response.text == "Internal Server Error"


def test_robustness_audit_rollback_allows_later_legitimate_append(database, workspace):
    org, actor, _ = workspace
    with database.begin() as db:
        db.execute(
            AuditLog.__table__.insert().values(
                actor_id=actor, organization_id=org, action="fixture.first"
            )
        )
    with pytest.raises(DBAPIError, match="append-only"), database.begin() as db:
        db.execute(text("DELETE FROM audit_logs"))
    with database.begin() as db:
        db.execute(
            AuditLog.__table__.insert().values(
                actor_id=actor, organization_id=org, action="fixture.second"
            )
        )
        assert set(db.scalars(select(AuditLog.action))) == {"fixture.first", "fixture.second"}
