from datetime import date

import pytest
from fastapi.testclient import TestClient
from matrix_support import identity, seed_doc, seed_org
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from app.documents.models import Document
from app.identity.models import AuditLog, Membership
from app.purchasing.models import PurchaseOrder, Vendor
from app.reporting.models import Notification
from app.settings import Settings
from scripts.seed_demo import invoice_pdf

pytestmark = [pytest.mark.tenant_matrix, pytest.mark.security, pytest.mark.api]
ROLES = ("super_admin", "org_admin", "finance_manager", "accountant", "viewer")
ALLOW = {
    "read": set(ROLES),
    "upload": {"super_admin", "org_admin", "accountant"},
    "edit": {"super_admin", "org_admin", "accountant"},
    "delete": {"super_admin", "org_admin"},
    "approve": {"super_admin", "org_admin", "finance_manager"},
    "vendor": {"super_admin", "org_admin", "finance_manager"},
    "settings": {"super_admin", "org_admin"},
}


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("action", ALLOW)
def test_tenant_role_permission_matches_response_and_document_state(
    client: TestClient, database: Engine, settings: Settings, tmp_path, role: str, action: str
) -> None:
    settings.document_storage = tmp_path
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        owner, _ = identity(db, org, settings)
        _, headers = identity(db, org, settings, role)
        doc, _, _ = seed_doc(db, org.id, owner.id)
        db.commit()
    scope = f"/organizations/{org.id}"
    item = f"{scope}/documents/{doc.id}"
    request = {
        "read": ("GET", f"{scope}/invoices", {}),
        "upload": (
            "POST",
            f"{scope}/documents",
            {"files": {"file": ("role.pdf", invoice_pdf(41))}},
        ),
        "edit": ("PUT", f"{item}/review/fields", {"json": {"fields": {"total": "21.45"}}}),
        "delete": ("DELETE", item, {}),
        "approve": ("POST", f"{item}/review/decision", {"json": {"action": "approve"}}),
        "vendor": ("POST", f"{scope}/purchasing/vendors", {"json": {"name": "Allowed vendor"}}),
        "settings": ("GET", f"{scope}/settings", {}),
    }
    method, path, payload = request[action]
    response = client.request(method, path, headers=headers, **payload)
    allowed = role in ALLOW[action]
    if not allowed:
        assert response.status_code == 403
        assert response.json() == {"detail": "Permission denied"}
    else:
        assert response.status_code == {"upload": 201, "delete": 204, "vendor": 201}.get(
            action, 200
        )
        if action == "read":
            assert response.json()["items"][0]["document_id"] == str(doc.id)
        if action == "upload":
            assert response.json()["title"] == "role.pdf"
            assert response.json()["status"] == "queued"
        if action == "edit":
            assert response.json()["fields"]["total"]["value"] == "21.45"
        if action == "vendor":
            assert response.json()["name"] == "Allowed vendor"
        if action == "settings":
            assert response.json()["name"] == org.name
    with Session(database) as db:
        stored = db.get_one(Document, doc.id)
        assert (stored.deleted_at is not None) is (allowed and action == "delete")
        assert (stored.status == "approved") is (allowed and action == "approve")
        assert (stored.status == "needs_review") is (allowed and action == "edit")


@pytest.mark.parametrize(
    "resource",
    ["document", "invoice", "vendor", "po", "audit", "report", "notification", "download"],
)
def test_tenant_foreign_resource_never_returns_the_owner_data(
    client: TestClient, database: Engine, settings: Settings, resource: str
) -> None:
    with Session(database, expire_on_commit=False) as db:
        owner_org = seed_org(db, "Private billing")
        other_org = seed_org(db, "Unrelated billing")
        owner, allowed = identity(db, owner_org, settings)
        _, forbidden = identity(db, other_org, settings)
        doc, _, _ = seed_doc(db, owner_org.id, owner.id, title="Private document")
        vendor = Vendor(organization_id=owner_org.id, name="Private supplier")
        db.add(vendor)
        db.flush()
        db.add_all(
            [
                PurchaseOrder(
                    organization_id=owner_org.id,
                    vendor_id=vendor.id,
                    number="PRIVATE-PO",
                    currency="INR",
                    order_date=date(2026, 1, 1),
                ),
                AuditLog(actor_id=owner.id, action="private.action", organization_id=owner_org.id),
            ]
        )
        notice = Notification(
            organization_id=owner_org.id, document_id=doc.id, user_id=owner.id, action="approved"
        )
        db.add(notice)
        db.commit()
    scope = f"/organizations/{owner_org.id}"
    request = {
        "document": ("GET", f"{scope}/documents/{doc.id}", "Private document"),
        "invoice": ("GET", f"{scope}/invoices", str(doc.id)),
        "vendor": ("GET", f"{scope}/purchasing/vendors", "Private supplier"),
        "po": ("GET", f"{scope}/purchasing/orders", "PRIVATE-PO"),
        "audit": ("GET", f"{scope}/audit", "private.action"),
        "report": ("GET", f"{scope}/reports/invoices/csv", "Private document"),
        "notification": ("POST", f"/notifications/{notice.id}/read", str(notice.id)),
        "download": ("POST", f"{scope}/documents/{doc.id}/versions/1/download-ticket", "ticket"),
    }
    method, url, evidence = request[resource]
    rejected = client.request(method, url, headers=forbidden)
    assert rejected.status_code == (404 if resource == "notification" else 403)
    assert evidence not in rejected.text
    accepted = client.request(method, url, headers=allowed)
    assert accepted.status_code == 200
    assert evidence in accepted.text


def test_tenant_same_actor_can_purchase_in_one_org_and_only_read_in_another(
    client: TestClient, database: Engine, settings: Settings
) -> None:
    with Session(database, expire_on_commit=False) as db:
        left, right = seed_org(db, "Purchasing"), seed_org(db, "Read only")
        actor, headers = identity(db, left, settings, "finance_manager")
        db.add(Membership(organization_id=right.id, user_id=actor.id, role_name="viewer"))
        db.commit()
    assert (
        client.post(
            f"/organizations/{left.id}/purchasing/vendors",
            headers=headers,
            json={"name": "Local supplier"},
        ).json()["name"]
        == "Local supplier"
    )
    response = client.post(
        f"/organizations/{right.id}/purchasing/vendors",
        headers=headers,
        json={"name": "Foreign supplier"},
    )
    assert response.status_code == 403
    assert client.get(f"/organizations/{right.id}/purchasing/vendors", headers=headers).json() == []


def test_tenant_accountant_cannot_promote_another_verified_user(
    client: TestClient, database: Engine, settings: Settings
) -> None:
    with Session(database, expire_on_commit=False) as db:
        org = seed_org(db)
        accountant, headers = identity(db, org, settings, "accountant")
        viewer, _ = identity(db, org, settings, "viewer")
        db.commit()
    response = client.put(
        f"/organizations/{org.id}/members",
        headers=headers,
        json={"email": viewer.email, "role": "org_admin"},
    )
    assert response.status_code == 403
    with Session(database) as db:
        assert db.get_one(Membership, (org.id, viewer.id)).role_name == "viewer"
        assert db.get_one(Membership, (org.id, accountant.id)).role_name == "accountant"
