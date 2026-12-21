from io import BytesIO
from pathlib import Path
from uuid import UUID

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents import service
from app.extraction.jobs import claim, finish
from app.extraction.models import ProcessingJob
from app.extraction.providers import LocalProvider
from app.identity.models import User
from app.review.models import ApprovalAction
from app.settings import Settings


def member(client: TestClient, deliveries: dict, email: str) -> tuple[UUID, dict[str, str]]:
    payload = {"email": email, "password": "review workflow test password", "organization": email}
    assert client.post("/auth/register", json=payload).status_code == 202
    assert (
        client.post("/auth/verify-email", json={"token": deliveries[email, "verify"]}).status_code
        == 200
    )
    result = client.post("/auth/login", json={"email": email, "password": payload["password"]})
    assert result.status_code == 200
    headers = {"Authorization": f"Bearer {result.json()['access_token']}"}
    org = client.get("/auth/me", headers=headers).json()["organizations"][0]["id"]
    return UUID(org), headers


def test_human_confirmation_approval_and_audit(
    client: TestClient,
    deliveries: dict,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
) -> None:
    settings.document_storage = tmp_path
    email = "review-owner@example.com"
    organization, owner = member(client, deliveries, email)
    _, stranger = member(client, deliveries, "review-stranger@example.com")
    with Session(database, expire_on_commit=False) as db:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        doc = service.upload(
            db,
            settings,
            organization,
            user.id,
            "invoice.pdf",
            BytesIO(b"%PDF-1.7\nInvoice fixture\n"),
        )
        job = db.scalar(select(ProcessingJob).where(ProcessingJob.organization_id == organization))
        assert job is not None
        claimed = claim(db, job.id, organization)
        assert claimed and claimed[0].lease_id
        fields = LocalProvider().extract(["INVOICE\nVendor: Example\nTotal: 100.00"])
        finish(
            db,
            job.id,
            organization,
            claimed[0].lease_id,
            state={"document_type": "invoice", "provider": "local", "fields": fields},
        )
        doc_id = doc.id
    endpoint = f"/organizations/{organization}/documents/{doc_id}/review"
    assert client.get(endpoint, headers=stranger).status_code == 403
    before = client.get(endpoint, headers=owner).json()
    assert before["status"] == "needs_review"
    findings = client.get(endpoint.removesuffix("/review") + "/findings", headers=owner).json()
    assert findings["risk"]["level"] == "high"
    assert findings["risk"]["reasons"]
    assert (
        client.post(f"{endpoint}/decision", headers=owner, json={"action": "approve"}).status_code
        == 409
    )
    edit = client.put(f"{endpoint}/fields", headers=owner, json={"fields": {"total": "120.00"}})
    assert edit.status_code == 200
    assert edit.json()["fields"]["total"]["value"] == "120.00"
    assert (
        client.post(
            f"{endpoint}/comments", headers=owner, json={"message": "Verified original"}
        ).status_code
        == 200
    )
    assert client.post(f"{endpoint}/confirm", headers=owner).json()["status"] == "confirmed"
    approved = client.post(f"{endpoint}/decision", headers=owner, json={"action": "approve"})
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    assert client.post(f"{endpoint}/reprocess", headers=owner).status_code == 409
    with Session(database) as db:
        edit_action = db.scalar(select(ApprovalAction).where(ApprovalAction.action == "edited"))
        assert edit_action is not None and edit_action.change is not None
        assert edit_action.change["total"]["old"]["value"] == "100.00"
        assert edit_action.change["total"]["new"]["value"] == "120.00"


def test_rejected_invoice_can_be_reprocessed_with_a_new_version(
    client: TestClient,
    deliveries: dict,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
) -> None:
    settings.document_storage = tmp_path
    organization, owner = member(client, deliveries, "reject-review@example.com")
    base = f"/organizations/{organization}/documents"
    uploaded = client.post(
        base, headers=owner, files={"file": ("review.pdf", b"%PDF-1.7\nReview fixture")}
    )
    assert uploaded.status_code == 201
    resource = f"{base}/{uploaded.json()['id']}"
    fields = LocalProvider().extract(["INVOICE\nInvoice Number: R-1\nVendor: Example"])
    with Session(database, expire_on_commit=False) as db:
        initial = db.scalar(select(ProcessingJob))
        assert initial is not None
        taken = claim(db, initial.id, organization)
        assert taken is not None and taken[0].lease_id is not None
        finish(
            db,
            initial.id,
            organization,
            taken[0].lease_id,
            state={"document_type": "invoice", "provider": "local", "fields": fields},
        )
    decision = f"{resource}/review/decision"
    assert client.post(decision, headers=owner, json={"action": "reject"}).status_code == 422
    rejected = client.post(
        decision, headers=owner, json={"action": "reject", "message": "Missing reference"}
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["history"][-1]["message"] == "Missing reference"
    queued = client.post(f"{resource}/review/reprocess", headers=owner)
    assert queued.status_code == 200
    assert queued.json()["status"] == "queued"
    versions = client.get(f"{resource}/versions", headers=owner).json()
    assert [version["number"] for version in versions] == [2, 1]

    with Session(database, expire_on_commit=False) as db:
        retry = db.scalar(select(ProcessingJob).where(ProcessingJob.status == "queued"))
        assert retry is not None
        claimed = claim(db, retry.id, organization)
        assert claimed is not None and claimed[0].lease_id is not None
        finish(
            db,
            retry.id,
            organization,
            claimed[0].lease_id,
            state={"document_type": "invoice", "provider": "local", "fields": fields},
        )
        assert set(db.scalars(select(ApprovalAction.action))) == {"rejected", "reprocessed"}
    assert client.get(f"{resource}/review", headers=owner).json()["status"] == "needs_review"
