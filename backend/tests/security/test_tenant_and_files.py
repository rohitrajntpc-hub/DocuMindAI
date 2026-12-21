from datetime import timedelta
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents import api as document_api
from app.documents.storage import LocalStorage
from app.identity.security import utcnow
from app.settings import Settings
from app.validation.models import DuplicateMatch, InvoiceRecord

PDF = b"%PDF-1.7\nAudit test fixture\n%%EOF"
PASSWORD = "isolated audit fixture password"


def account(client: TestClient, deliveries: dict, email: str) -> tuple[str, dict[str, str]]:
    assert (
        client.post(
            "/auth/register",
            json={
                "email": email,
                "password": PASSWORD,
                "organization": email,
            },
        ).status_code
        == 202
    )
    assert (
        client.post("/auth/verify-email", json={"token": deliveries[email, "verify"]}).status_code
        == 200
    )
    login = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    profile = client.get("/auth/me", headers=headers).json()
    return f"/organizations/{profile['organizations'][0]['id']}", headers


def upload(client: TestClient, scope: str, headers: dict[str, str], name: str = "audit.pdf") -> str:
    result = client.post(f"{scope}/documents", headers=headers, files={"file": (name, PDF)})
    assert result.status_code == 201, result.text
    return result.json()["id"]


def test_audit_tenant_boundary_for_documents_invoice_data_audit_and_exports(
    client: TestClient,
    deliveries: dict,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
) -> None:
    settings.document_storage = tmp_path
    scope_a, headers_a = account(client, deliveries, "audit-a@example.com")
    scope_b, headers_b = account(client, deliveries, "audit-b@example.com")
    doc_b = upload(client, scope_b, headers_b, "tenant-b-invoice.pdf")
    from app.documents.models import DocumentVersion

    with Session(database) as db:
        version = db.scalar(
            select(DocumentVersion).where(DocumentVersion.document_id == UUID(doc_b))
        )
        assert version is not None
        db.add(
            InvoiceRecord(
                organization_id=version.organization_id,
                document_version_id=version.id,
                vendor_key="tenantb",
                invoice_key="auditb",
                content_sha256=version.content_sha256,
                total=Decimal("317.42"),
                currency="USD",
            )
        )
        db.commit()
    for suffix in (
        f"/documents/{doc_b}",
        f"/documents/{doc_b}/findings",
        f"/documents/{doc_b}/extraction",
        "/invoices",
        f"/invoices/{doc_b}/lines",
        "/audit",
        "/reports/invoices/csv",
        "/reports/invoices/pdf",
    ):
        assert client.get(scope_b + suffix, headers=headers_b).status_code == 200
        response = client.get(scope_b + suffix, headers=headers_a)
        assert response.status_code == 403, suffix
        assert "tenant-b-invoice" not in response.text
    assert client.get(f"{scope_a}/documents/{doc_b}/findings", headers=headers_a).status_code == 404
    assert client.get(f"{scope_a}/invoices/{doc_b}/lines", headers=headers_a).status_code == 404
    assert client.get(f"{scope_a}/invoices", headers=headers_a).json()["items"] == []
    assert "317.42" in client.get(f"{scope_b}/reports/invoices/csv", headers=headers_b).text
    assert "317.42" not in client.get(f"{scope_a}/reports/invoices/csv", headers=headers_a).text


def test_audit_viewer_cannot_approve_or_delete(
    client: TestClient,
    deliveries: dict,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
) -> None:
    settings.document_storage = tmp_path
    scope, owner = account(client, deliveries, "owner-audit@example.com")
    _, viewer = account(client, deliveries, "viewer-audit@example.com")
    assert (
        client.put(
            f"{scope}/members",
            headers=owner,
            json={
                "email": "viewer-audit@example.com",
                "role": "viewer",
            },
        ).status_code
        == 200
    )
    document_id = upload(client, scope, owner)
    from app.documents.models import Document

    with Session(database) as db:
        db.get_one(Document, UUID(document_id)).status = "confirmed"
        db.commit()
    resource = f"{scope}/documents/{document_id}"
    assert client.get(resource, headers=viewer).status_code == 200
    assert (
        client.post(
            f"{resource}/review/decision", headers=viewer, json={"action": "approve"}
        ).status_code
        == 403
    )
    assert client.delete(resource, headers=viewer).status_code == 403
    assert client.get(resource, headers=owner).json()["status"] == "confirmed"
    assert (
        client.post(
            f"{resource}/review/decision", headers=owner, json={"action": "approve"}
        ).status_code
        == 200
    )


def test_upload_rejects_fake_pdf_and_oversize_and_confines_paths(
    client: TestClient,
    deliveries: dict,
    settings: Settings,
    tmp_path: Path,
) -> None:
    root = tmp_path / "storage"
    settings.document_storage = root
    settings.document_max_bytes = 128
    scope, headers = account(client, deliveries, "audit-uploads@example.com")
    route = f"{scope}/documents"
    assert (
        client.post(
            route,
            headers=headers,
            files={
                "file": ("renamed.pdf", b"MZ" + bytes(64), "application/pdf"),
            },
        ).status_code
        == 415
    )
    assert (
        client.post(
            route,
            headers=headers,
            files={
                "file": ("oversize.pdf", PDF + bytes(128), "application/pdf"),
            },
        ).status_code
        == 413
    )
    assert not list(root.iterdir())
    doc = upload(client, scope, headers, r"..\..\sample.pdf")
    assert client.get(f"{route}/{doc}", headers=headers).json()["title"] == "sample.pdf"
    assert not (tmp_path / "sample.pdf").exists()
    with pytest.raises(ValueError):
        LocalStorage(root).path("../sample.pdf")


def test_audit_download_ticket_expires(
    client: TestClient,
    deliveries: dict,
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings.document_storage = tmp_path
    scope, headers = account(client, deliveries, "audit-ticket@example.com")
    document_id = upload(client, scope, headers)
    version = f"{scope}/documents/{document_id}/versions/1"

    def grant() -> str:
        response = client.post(f"{version}/download-ticket", headers=headers)
        assert response.status_code == 200
        return response.json()["ticket"]

    assert (
        client.get(
            f"{version}/content",
            headers={
                **headers,
                "X-Download-Ticket": grant(),
            },
        ).status_code
        == 200
    )
    monkeypatch.setattr(document_api, "utcnow", lambda: utcnow() - timedelta(minutes=2))
    assert (
        client.get(
            f"{version}/content",
            headers={
                **headers,
                "X-Download-Ticket": grant(),
            },
        ).status_code
        == 403
    )


@pytest.mark.parametrize("retire", ["delete", "replace"])
def test_duplicate_findings_only_include_current_active_invoices(
    retire: str,
    client: TestClient,
    deliveries: dict,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
) -> None:
    import pymupdf

    from app.documents.models import DocumentVersion
    from app.extraction.jobs import claim, finish
    from app.extraction.models import ProcessingJob
    from app.extraction.providers import LocalProvider
    from app.extraction.workflow import run

    settings.document_storage = tmp_path / "storage"
    scope, headers = account(client, deliveries, "duplicate-audit@example.com")
    with pymupdf.open() as document:
        document.new_page().insert_text(
            (40, 40),
            "INVOICE\nVendor: Audit Vendor\nInvoice Number: AUD-01\nTotal: 10.00",
        )
        content = document.tobytes()

    def process_upload() -> str:
        response = client.post(
            f"{scope}/documents",
            headers=headers,
            files={"file": ("same.pdf", content)},
        )
        assert response.status_code == 201
        doc_id = response.json()["id"]
        with Session(database) as db:
            version = db.scalar(
                select(DocumentVersion).where(DocumentVersion.document_id == UUID(doc_id))
            )
            assert version is not None
            job = db.scalar(
                select(ProcessingJob).where(ProcessingJob.document_version_id == version.id)
            )
            assert job is not None
            taken = claim(db, job.id, version.organization_id)
            assert taken is not None and taken[0].lease_id is not None
            path = LocalStorage(settings.document_storage).path(version.storage_key)
            finish(
                db,
                job.id,
                version.organization_id,
                taken[0].lease_id,
                state=run(path, version.mime_type, LocalProvider()),
            )
        return doc_id

    first, second = process_upload(), process_upload()

    def matches(document_id: str) -> list[dict]:
        response = client.get(f"{scope}/documents/{document_id}/findings", headers=headers)
        assert response.status_code == 200, response.text
        return response.json()["duplicates"]

    duplicates = matches(second)
    assert len(duplicates) == 1
    assert duplicates[0]["reason"] == "Identical document content"
    if retire == "delete":
        response = client.delete(f"{scope}/documents/{first}", headers=headers)
        assert response.status_code == 204
    else:
        response = client.post(
            f"{scope}/documents/{first}/versions",
            headers=headers,
            files={"file": ("new.pdf", PDF)},
        )
        assert response.status_code == 201, response.text

    assert matches(second) == []
    analytics = client.get(f"{scope}/analytics", headers=headers)
    assert analytics.status_code == 200
    assert analytics.json()["duplicate_warnings"] == 0

    third = process_upload()
    assert len(matches(third)) == 1
    with Session(database) as db:
        stored = list(
            db.scalars(
                select(DuplicateMatch)
                .join(InvoiceRecord, InvoiceRecord.id == DuplicateMatch.invoice_id)
                .join(DocumentVersion, DocumentVersion.id == InvoiceRecord.document_version_id)
                .where(DocumentVersion.document_id == UUID(third))
            )
        )
        assert len(stored) == 1


def test_invoice_register_excludes_other_tenants_and_inactive_versions(
    client: TestClient,
    deliveries: dict,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
) -> None:
    from app.documents.models import DocumentVersion
    from app.extraction.models import ExtractionResult
    from app.extraction.providers import LocalProvider

    settings.document_storage = tmp_path
    scope, owner = account(client, deliveries, "register-a@example.com")
    other_scope, other = account(client, deliveries, "register-b@example.com")
    visible = upload(client, scope, owner, "Visible.pdf")
    replaced = upload(client, scope, owner, "Replaced.pdf")
    deleted = upload(client, scope, owner, "Deleted.pdf")
    foreign = upload(client, other_scope, other, "Foreign.pdf")
    fields = LocalProvider().extract(
        ["INVOICE\nInvoice Number: INV-021\nVendor: Example Supplies\nTotal: 14.25"]
    )
    with Session(database) as db:
        for identity in (visible, replaced, deleted, foreign):
            version = db.scalar(
                select(DocumentVersion).where(DocumentVersion.document_id == UUID(identity))
            )
            assert version is not None
            db.add(
                ExtractionResult(
                    organization_id=version.organization_id,
                    document_version_id=version.id,
                    document_type="invoice",
                    provider="local",
                    fields=fields.model_dump(mode="json"),
                )
            )
            db.add(
                InvoiceRecord(
                    organization_id=version.organization_id,
                    document_version_id=version.id,
                    vendor_key="examplesupplies",
                    invoice_key="inv021",
                    content_sha256=version.content_sha256,
                    total=Decimal("14.25"),
                    currency="INR",
                )
            )
        db.commit()
    assert client.delete(f"{scope}/documents/{deleted}", headers=owner).status_code == 204
    assert (
        client.post(
            f"{scope}/documents/{replaced}/versions",
            headers=owner,
            files={"file": ("new.pdf", PDF)},
        ).status_code
        == 201
    )

    assert client.get(f"{scope}/invoices", headers=other).status_code == 403
    response = client.get(f"{scope}/invoices?limit=1", headers=owner)
    assert response.status_code == 200, response.text
    page = response.json()
    assert page["has_more"] is False
    assert len(page["items"]) == 1
    item = page["items"][0]
    assert item["document_id"] == visible
    assert item["number"] == "INV-021"
    assert item["vendor"] == "Example Supplies"
    assert item["total"] == "14.25"
    assert client.get(f"{scope}/invoices?offset=1", headers=owner).json()["items"] == []
