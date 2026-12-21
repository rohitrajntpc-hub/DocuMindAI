from io import BytesIO
from pathlib import Path
from uuid import UUID

import pytest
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


@pytest.mark.parametrize(
    ("total", "currency", "finance_required"),
    [
        ("99.99", "INR", False),
        ("100.00", "INR", False),
        ("100.01", "INR", True),
        ("10.00", "USD", True),
    ],
)
def test_approval_threshold_routes_invoices_and_checks_roles(
    client: TestClient,
    deliveries: dict,
    database: Engine,
    settings: Settings,
    tmp_path: Path,
    total: str,
    currency: str,
    finance_required: bool,
) -> None:
    settings.document_storage = tmp_path
    org, admin = member(client, deliveries, "threshold-admin@example.com")
    _, accountant = member(client, deliveries, "threshold-accounts@example.com")
    _, finance = member(client, deliveries, "threshold-finance@example.com")
    scope = f"/organizations/{org}"
    for email, role in (
        ("threshold-accounts@example.com", "accountant"),
        ("threshold-finance@example.com", "finance_manager"),
    ):
        assert (
            client.put(
                f"{scope}/members", headers=admin, json={"email": email, "role": role}
            ).status_code
            == 200
        )
    configured = {
        "name": "Billing",
        "validation_locale": "IN",
        "external_ai_enabled": False,
        "approval_threshold": "100.00",
        "approval_currency": "INR",
    }
    assert client.put(f"{scope}/settings", headers=finance, json=configured).status_code == 403
    changed = client.put(f"{scope}/settings", headers=admin, json=configured)
    assert changed.status_code == 200
    assert changed.json()["approval_threshold"] == "100.00"
    legacy = {key: configured[key] for key in ("name", "validation_locale", "external_ai_enabled")}
    assert (
        client.put(f"{scope}/settings", headers=admin, json=legacy).json()["approval_threshold"]
        == "100.00"
    )
    upload = client.post(
        f"{scope}/documents", headers=accountant, files={"file": ("policy.pdf", b"%PDF-1.7\n")}
    )
    assert upload.status_code == 201
    endpoint = f"{scope}/documents/{upload.json()['id']}/review"
    fields = LocalProvider().extract(
        [f"INVOICE\nVendor: Example\nTotal: {total}\nCurrency: {currency}"]
    )
    with Session(database, expire_on_commit=False) as db:
        job = db.scalar(select(ProcessingJob))
        assert job is not None
        lease = claim(db, job.id, org)
        assert lease is not None and lease[0].lease_id is not None
        finish(
            db,
            job.id,
            org,
            lease[0].lease_id,
            state={"document_type": "invoice", "provider": "local", "fields": fields},
        )

    assert client.post(f"{endpoint}/confirm", headers=finance).status_code == 403
    if not finance_required:
        assert client.post(f"{endpoint}/confirm", headers=admin).status_code == 403
    submitted = client.post(f"{endpoint}/confirm", headers=accountant)
    assert submitted.status_code == 200, submitted.text
    assert submitted.json()["status"] == "confirmed"
    assert submitted.json()["requires_finance_approval"] is finance_required
    decision = f"{endpoint}/decision"
    assert client.post(decision, headers=accountant, json={"action": "approve"}).status_code == 403
    if finance_required:
        assert client.post(decision, headers=admin, json={"action": "approve"}).status_code == 403
        relaxed = {**configured, "approval_threshold": None}
        assert client.put(f"{scope}/settings", headers=admin, json=relaxed).status_code == 200
        assert client.post(decision, headers=admin, json={"action": "approve"}).status_code == 403
    approver = finance if finance_required else admin
    approved = client.post(decision, headers=approver, json={"action": "approve"})
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    with Session(database) as db:
        action = db.scalar(select(ApprovalAction).where(ApprovalAction.action == "confirmed"))
        assert action is not None and action.change is not None
        expected = "finance_manager" if finance_required else "accountant"
        assert action.change["approval_route"] == expected
