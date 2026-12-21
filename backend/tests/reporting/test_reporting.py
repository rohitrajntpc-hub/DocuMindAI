from decimal import Decimal
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document, DocumentVersion
from app.identity.models import User
from app.reporting.notifications import notify
from app.validation.models import InvoiceRecord


def test_report_formats_settings_and_notifications(
    client: TestClient,
    deliveries: dict,
    database: Engine,
) -> None:
    address = "reports@example.com"
    password = "reporting account password"
    payload = {"email": address, "password": password, "organization": "Reporting"}
    assert client.post("/auth/register", json=payload).status_code == 202
    assert (
        client.post("/auth/verify-email", json={"token": deliveries[address, "verify"]}).status_code
        == 200
    )
    response = client.post("/auth/login", json={"email": address, "password": password})
    assert response.status_code == 200
    headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    organization = UUID(client.get("/auth/me", headers=headers).json()["organizations"][0]["id"])
    endpoint = f"/organizations/{organization}"
    settings = {"name": "Reports updated", "validation_locale": "US", "external_ai_enabled": False}
    updated = client.put(f"{endpoint}/settings", headers=headers, json=settings)
    assert updated.status_code == 200
    expected = {**settings, "approval_threshold": None, "approval_currency": "INR"}
    assert updated.json() == expected
    assert client.get(f"{endpoint}/settings", headers=headers).json() == expected
    with Session(database) as db:
        user = db.scalar(select(User).where(User.email == address))
        assert user is not None
        doc = Document(
            organization_id=organization, title="=formula", created_by=user.id, status="approved"
        )
        db.add(doc)
        db.flush()
        version = DocumentVersion(
            organization_id=organization,
            document_id=doc.id,
            number=1,
            original_name="invoice.pdf",
            mime_type="application/pdf",
            size=12,
            content_sha256="a" * 64,
            storage_key=uuid4().hex,
            created_by=user.id,
        )
        db.add(version)
        db.flush()
        db.add(
            InvoiceRecord(
                organization_id=organization,
                document_version_id=version.id,
                vendor_key="vendor",
                invoice_key="invoice",
                content_sha256="a" * 64,
                total=Decimal("25.10"),
                currency="USD",
            )
        )
        doc_id, creator_id = doc.id, user.id
        notify(db, doc, "approved")
        db.commit()
    csv_result = client.get(f"{endpoint}/reports/invoices/csv", headers=headers)
    assert csv_result.status_code == 200
    assert "'=formula" in csv_result.text
    assert "25.10" in csv_result.text
    pdf = client.get(f"{endpoint}/reports/invoices/pdf", headers=headers)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    notices = client.get("/notifications", headers=headers).json()
    assert len(notices) == 1 and notices[0]["read_at"] is None
    response = client.post(f"/notifications/{notices[0]['id']}/read", headers=headers)
    assert response.status_code == 200 and response.json()["read_at"] is not None
    with Session(database) as db:
        db.add(
            DocumentVersion(
                organization_id=organization,
                document_id=doc_id,
                number=2,
                original_name="new-version.pdf",
                mime_type="application/pdf",
                size=12,
                content_sha256="b" * 64,
                storage_key=uuid4().hex,
                created_by=creator_id,
            )
        )
        db.commit()
    new_report = client.get(f"{endpoint}/reports/invoices/csv", headers=headers)
    assert new_report.status_code == 200
    assert "25.10" not in new_report.text
